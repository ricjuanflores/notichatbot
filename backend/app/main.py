import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError
from pydantic import BaseModel, Field

from app.config import get_settings
from app.graph.builder import get_compiled_graph

app = FastAPI(title="Agente Noticiero API", version="1.0.0")


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    thread_id: str | None = None


class ChatResponse(BaseModel):
    anchor_speech: str
    suggested_questions: list[str]
    raw_data_summary: dict[str, Any]
    thread_id: str


def _thread_id(body: ChatRequest) -> str:
    return (body.thread_id or "").strip() or str(uuid.uuid4())


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _llm_http_error(exc: ChatGoogleGenerativeAIError) -> HTTPException:
    msg = str(exc)
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
        detail = (
            "Cuota de Google Gemini agotada o sin cupo para este modelo en tu proyecto. "
            "Opciones: esperar (el mensaje de error suele indicar segundos), cambiar GEMINI_MODEL en backend/.env "
            "(p. ej. gemini-1.5-flash o gemini-2.5-flash), o revisar facturación/cuotas en Google AI Studio."
        )
        return HTTPException(status_code=503, detail=detail)
    return HTTPException(status_code=502, detail=f"Error del modelo Gemini: {msg[:500]}")


@app.post("/api/chat", response_model=ChatResponse)
async def chat(body: ChatRequest) -> ChatResponse:
    tid = _thread_id(body)
    graph = get_compiled_graph()
    cfg = {"configurable": {"thread_id": tid}}
    try:
        out = await graph.ainvoke({"messages": [HumanMessage(content=body.message)]}, cfg)
    except ChatGoogleGenerativeAIError as e:
        raise _llm_http_error(e) from e
    return ChatResponse(
        anchor_speech=out.get("anchor_speech") or "",
        suggested_questions=out.get("suggested_questions") or [],
        raw_data_summary=out.get("raw_data_summary") or {},
        thread_id=tid,
    )


_LABELS = {
    "producer": "🎙️ Productor: extrayendo tema de búsqueda…",
    "newsapi": "📰 Reportero NewsAPI: buscando titulares…",
    "gnews": "🌍 Reportero GNews: buscando titulares…",
    "suggestions": "💡 Redacción: preparando preguntas sugeridas…",
    "anchor": "📺 Presentador: redactando el informativo…",
}


@app.websocket("/api/ws/chat")
async def chat_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    graph = get_compiled_graph()
    try:
        raw = await websocket.receive_text()
        payload = json.loads(raw)
        message = (payload.get("message") or "").strip()
        tid = (payload.get("thread_id") or "").strip() or str(uuid.uuid4())
        if not message:
            await websocket.send_json({"type": "error", "detail": "message required"})
            return

        cfg = {"configurable": {"thread_id": tid}}
        inp = {"messages": [HumanMessage(content=message)]}

        await websocket.send_json({"type": "thread", "thread_id": tid})

        async for update in graph.astream(inp, cfg, stream_mode="updates"):
            for node_name in update.keys():
                label = _LABELS.get(node_name, node_name)
                await websocket.send_json(
                    {
                        "type": "reporter_status",
                        "node": node_name,
                        "label": label,
                        "done": True,
                    }
                )

        final = await graph.aget_state(cfg)
        values = final.values or {}
        await websocket.send_json(
            {
                "type": "result",
                "anchor_speech": values.get("anchor_speech") or "",
                "suggested_questions": values.get("suggested_questions") or [],
                "raw_data_summary": values.get("raw_data_summary") or {},
                "thread_id": tid,
            }
        )
    except WebSocketDisconnect:
        return
    except json.JSONDecodeError:
        await websocket.send_json({"type": "error", "detail": "invalid JSON"})
    except ChatGoogleGenerativeAIError as e:
        http_exc = _llm_http_error(e)
        await websocket.send_json({"type": "error", "detail": http_exc.detail})
    except Exception as e:
        await websocket.send_json({"type": "error", "detail": str(e)})


def run() -> None:
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)


_root = Path(__file__).resolve().parent.parent.parent
_frontend_dist = _root / "frontend" / "dist"
if _frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="spa")


if __name__ == "__main__":
    run()
