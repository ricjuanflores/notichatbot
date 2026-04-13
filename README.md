# Agente Noticiero

Chatbot estilo noticiero con **FastAPI**, **LangGraph** (fan-out con `Send` en paralelo: NewsAPI, GNews y sugerencias), **Gemini** (Google AI Studio) y frontend **Vite + React + Tailwind**.

## Claves de API (backend)

Copia `backend/.env.example` a `backend/.env` y rellena los valores.

| Variable | Uso |
|----------|-----|
| `GOOGLE_API_KEY` | **Obligatoria** — LLM (Gemini): productor, sugerencias y presentador. [Google AI Studio](https://aistudio.google.com/apikey) |
| `NEWS_API_KEY` | Titulares NewsAPI. [NewsAPI](https://newsapi.org/register) |
| `GNEWS_API_KEY` | Titulares GNews. [Gnews.io](https://gnews.io/) |
| `GEMINI_MODEL` | Opcional — modelo Gemini (por defecto `gemini-2.5-flash`). Si ves errores 429, prueba otro modelo. |
| `STATION_NAME` | Opcional — marca del informativo para el nodo Ancla (por defecto `Allsavfe News`). |
| `CORS_ORIGINS` | Orígenes permitidos para el navegador (coma separada). En local suele incluir `http://localhost:5173`. |

Si falta una clave de noticias, esa fuente falla de forma controlada y el presentador lo menciona (“caída de señal”) y sigue con el resto.

## Desarrollo local

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # edita .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Documentación interactiva: `http://127.0.0.1:8000/docs`

### 2. Frontend

En otra terminal:

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173`.

El cliente habla con el API por **HTTP y WebSocket directos** (no hay proxy en Vite). Por defecto apunta a **`http://127.0.0.1:8000`**; el backend debe listar el origen del frontend en **`CORS_ORIGINS`** (el ejemplo ya incluye `http://localhost:5173`).

Si el API no está en ese host o puerto, crea `frontend/.env` a partir de `frontend/.env.example` y define **`VITE_API_URL`** (URL base sin barra final, por ejemplo `http://127.0.0.1:8000`). Detalle: `frontend/README.md`.

### Memoria de conversación

El cliente guarda `thread_id` en `localStorage`. El backend usa el checkpointer en memoria de LangGraph (`MemorySaver`) por hilo.

## Producción

### Opción A — Un solo servicio (API + SPA estática)

1. Construye el frontend: `cd frontend && npm run build`
2. Con el backend activado y existiendo `frontend/dist`, FastAPI puede montar la SPA en `/` (ver `backend/app/main.py`).
3. Ajusta `CORS_ORIGINS` al dominio público desde el que se sirva la web.

Si la SPA y el API comparten el mismo origen, el build puede omitir `VITE_API_URL` y el cliente usará el origen actual en el navegador. Si no, define `VITE_API_URL` al hacer `npm run build`.

### Opción B — Frontend y API en dominios distintos

- Genera `frontend/dist` con **`VITE_API_URL`** apuntando a la URL pública del API (solo se inyecta en tiempo de build).
- Configura **`CORS_ORIGINS`** en el backend con la URL exacta del frontend.

### Proxy inverso (HTTPS / WebSocket)

Si usas Nginx u otro balanceador delante de Uvicorn, habilita **WebSocket** para `/api/ws/chat` (`Upgrade`, `Connection`).

## Endpoints

- `GET /health` — comprobación de salud
- `POST /api/chat` — cuerpo JSON `{ "message": "...", "thread_id": "opcional" }`
- `WS /api/ws/chat` — mismo payload por texto; emite `reporter_status` y al final `result`

## Estructura del repositorio

| Ruta | Contenido |
|------|------------|
| `backend/app/graph/` | Grafo LangGraph, nodos y `Send` en paralelo |
| `backend/app/main.py` | FastAPI, CORS, REST, WebSocket, SPA opcional |
| `frontend/src/lib/api.ts` | Base URL del API (`VITE_API_URL`) y URLs de WebSocket |
| `frontend/src/App.tsx` | Chat, quick replies, Markdown, estado de reporteros |

Más detalle solo del frontend: **`frontend/README.md`**.
