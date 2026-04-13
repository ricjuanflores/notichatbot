import json
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.types import Send

from app.config import get_settings
from app.graph.state import GraphState
from app.llm import get_chat_model
from app.services.news_clients import fetch_gnews_headlines, fetch_newsapi_headlines


def _last_user_text(state: GraphState) -> str:
    for m in reversed(state["messages"]):
        if isinstance(m, HumanMessage):
            return (m.content or "").strip()
    return ""


def _format_history_for_prompt(state: GraphState, max_messages: int = 12) -> str:
    lines: list[str] = []
    for m in state["messages"][-max_messages:]:
        if isinstance(m, HumanMessage):
            lines.append(f"Usuario: {m.content}")
        elif isinstance(m, AIMessage) and m.content:
            lines.append(f"Presentador: {m.content}")
    return "\n".join(lines) if lines else "(sin historial previo)"


async def producer_node(state: GraphState) -> dict:
    """Extrae el término de búsqueda y reinicia campos del turno."""
    user_text = _last_user_text(state)
    llm = get_chat_model(temperature=0.2)
    prompt = f"""Eres un editor de sala de redacción. Del último mensaje del usuario, extrae UN solo término o frase corta para buscar noticias (keyword).
Si pide "noticias de X", la keyword es X. Responde SOLO JSON válido: {{"keyword": "..."}}
Mensaje: {user_text}"""
    raw = await llm.ainvoke([HumanMessage(content=prompt)])
    text = (raw.content or "").strip()
    keyword = user_text[:80]
    try:
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            data = json.loads(m.group())
            keyword = (data.get("keyword") or keyword).strip()
    except json.JSONDecodeError:
        pass
    if not keyword:
        keyword = "world news"
    return {
        "keyword": keyword,
        "newsapi_headlines": [],
        "gnews_headlines": [],
        "newsapi_error": None,
        "gnews_error": None,
        "suggested_questions": [],
        "anchor_speech": "",
        "raw_data_summary": {},
    }


def route_parallel(state: GraphState) -> list[Send]:
    """Fan-out real: NewsAPI, GNews y sugerencias en paralelo (LangGraph Send)."""
    return [
        Send("newsapi", state),
        Send("gnews", state),
        Send("suggestions", state),
    ]


async def newsapi_node(state: GraphState) -> dict:
    kw = state.get("keyword") or "news"
    headlines, err = await fetch_newsapi_headlines(kw)
    return {
        "newsapi_headlines": headlines,
        "newsapi_error": err,
    }


async def gnews_node(state: GraphState) -> dict:
    kw = state.get("keyword") or "news"
    headlines, err = await fetch_gnews_headlines(kw)
    return {
        "gnews_headlines": headlines,
        "gnews_error": err,
    }


_SUGGESTIONS_SYSTEM = """Eres un asistente de redacción para un noticiero. Tu salida alimenta "quick replies" en el chat.

Criterio de aceptación (contexto): si en el historial ya se trató a fondo un tema o entidad (ej. "Bitcoin", un país, un sector),
las preguntas NUEVAS no deben volver a centrar la conversación en ese mismo eje de forma redundante.
Explora otros frentes: regulación, impacto social, comparación regional, opiniones de expertos, datos macro, futuro próximo, ética, etc.

Genera exactamente 3 preguntas breves que el usuario podría hacer al presentador. Responde SOLO con JSON válido:
{"questions": ["...", "...", "..."]}"""


async def suggestions_node(state: GraphState) -> dict:
    llm = get_chat_model(temperature=0.7)
    history = _format_history_for_prompt(state)
    keyword = state.get("keyword") or ""
    user = HumanMessage(
        content=(
            f'Tema actual de búsqueda (última petición): "{keyword}"\n\n'
            f"Historial reciente de la conversación:\n{history}\n\n"
            "Instrucciones: identifica temas o entidades ya desarrollados en el historial y evita sugerir "
            "preguntas que repitan el mismo foco (ej. si Bitcoin ya fue el eje del diálogo, no propongas otra pregunta "
            'tipo "¿qué pasa con Bitcoin?" salvo un ángulo inequívocamente distinto). '
            "Varía el ángulo entre las 3 preguntas."
        )
    )
    raw = await llm.ainvoke([SystemMessage(content=_SUGGESTIONS_SYSTEM), user])
    text = (raw.content or "").strip()
    questions: list[str] = []
    try:
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            data = json.loads(m.group())
            questions = data.get("questions") or []
    except json.JSONDecodeError:
        pass
    # Fallback sin repetir el keyword en las tres: cumple contextual awareness si falla el JSON del modelo.
    _fallback = [
        "¿Qué lectura hacen los analistas sobre las consecuencias a medio plazo?",
        "¿Hay reacciones institucionales o regulatorias destacadas?",
        "¿Qué escenarios podrían abrirse en las próximas semanas?",
    ]
    if len(questions) < 3:
        questions = (questions + _fallback)[:3]
    return {"suggested_questions": questions[:3]}


async def anchor_node(state: GraphState) -> dict:
    llm = get_chat_model(temperature=0.45)
    station = get_settings().station_name.strip() or "Allsavfe News"
    kw = state.get("keyword") or ""
    n1 = state.get("newsapi_headlines") or []
    n2 = state.get("gnews_headlines") or []
    e1 = state.get("newsapi_error")
    e2 = state.get("gnews_error")

    def fmt_reportero(name_api: str, items: list[dict], failed: bool) -> str:
        if failed:
            return f"(Este reportero no pudo entregar nota: fallo técnico o sin conexión con {name_api}.)"
        if not items:
            return f"(Sin titulares devueltos por {name_api} para esta búsqueda.)"
        parts = []
        for i, a in enumerate(items, 1):
            parts.append(
                f"{i}. **{a.get('title', '').strip()}** — {str(a.get('description', ''))[:220]}"
            )
            if a.get("source"):
                parts[-1] += f" (Fuente: {a.get('source')})"
        return "\n".join(parts)

    apologies = []
    if e1:
        apologies.append(
            "Pedimos disculpas a nuestra audiencia: momentáneamente tenemos una caída de señal "
            "desde nuestra fuente de prensa internacional (NewsAPI)."
        )
    if e2:
        apologies.append(
            "Asimismo, registramos una intermitencia en la línea con GNews; seguimos en directo con el material disponible."
        )

    sys = SystemMessage(
        content=(
            "Eres un presentador de noticias profesional de televisión (informativo serio pero cercano). "
            "No suenes como un buscador web. Usa Markdown (**negritas**, listas breves si ayudan).\n\n"
            "Estructura OBLIGATORIA del monólogo (respeta el orden y las etiquetas de reporteros):\n"
            "1) Saludo breve y enganche al tema (p. ej. «¡Buenas tardes!» / «Buenos días» o «Estamos cubriendo…») acorde al tema.\n"
            "2) Una frase de **directo** que nombre la cadena del informativo y el asunto buscado.\n"
            "3) Un bloque claro atribuido al **Reportero 1** (NewsAPI): debe empezar con algo como "
            "«Según nuestro reportero 1, …» y resumir con tus palabras lo que ese material aporta (titulares/datos), sin inventar hechos que no estén en el material.\n"
            "4) Otro bloque atribuido al **Reportero 2** (GNews): debe empezar con algo como "
            "«Según nuestro reportero 2, …» y resumir lo recopilado de esa fuente igual que arriba.\n"
            "5) Si una fuente falló o no hay titulares, dilo en el bloque de ese reportero (disculpa breve por caída de señal o ausencia de datos) y no inventes noticias de esa fuente.\n"
            "6) Cierre muy breve de continuidad (sin despedida larga).\n\n"
            "Importante: **Reportero 1 siempre = NewsAPI** y **Reportero 2 siempre = GNews**. "
            "No mezcles en un solo párrafo lo de ambos sin decir de qué reportero viene cada parte."
        )
    )
    user = HumanMessage(
        content=(
            f"Cadena / marca del informativo: **{station}**.\n"
            f"Tema / keyword de la pieza: {kw}\n\n"
            "### Material entregado por el Reportero 1 (NewsAPI)\n"
            f"{fmt_reportero('NewsAPI', n1, bool(e1))}\n\n"
            "### Material entregado por el Reportero 2 (GNews)\n"
            f"{fmt_reportero('GNews', n2, bool(e2))}\n\n"
            "### Incidencias de producción\n"
            f"{' '.join(apologies) if apologies else 'Ninguna.'}\n\n"
            "Redacta el monólogo siguiendo la estructura del sistema. "
            "Si hay incidencias, intégralas al inicio o en el bloque del reportero afectado."
        )
    )
    raw = await llm.ainvoke([sys, user])
    anchor_text = (raw.content or "").strip()

    count = len(n1) + len(n2)
    if e1 and e2:
        sentiment = "Sin cobertura completa"
    elif e1 or e2:
        sentiment = "Mixto (fuente parcial)"
    else:
        sentiment = "Neutral"

    raw_summary = {"news_count": count, "market_sentiment": sentiment}

    return {
        "anchor_speech": anchor_text,
        "raw_data_summary": raw_summary,
        "messages": [AIMessage(content=anchor_text)],
    }
