# Frontend — Agente Noticiero

Interfaz de chat (Vite + React + TypeScript + Tailwind) para el noticiero: mensajes, **quick replies**, estado de reporteros vía WebSocket y renderizado Markdown.

Las peticiones HTTP y WebSocket van **directamente al backend** usando una URL base configurable (`VITE_API_URL`). El backend debe tener **CORS** configurado con el origen del frontend (p. ej. `http://localhost:5173` en local).

## Requisitos

| Requisito | Notas |
|-----------|--------|
| **Node.js** | LTS actual (p. ej. **20.x** o **22.x**). [nodejs.org](https://nodejs.org/) |
| **npm** | Incluido con Node. |
| **Backend FastAPI** | Por defecto se asume **http://127.0.0.1:8000** en modo desarrollo. Sin backend en marcha, el chat fallará. |

No hace falta Python en esta carpeta; el API está en `../backend/`.

## Configuración rápida en local

1. Dependencias:

   ```bash
   cd frontend
   npm install
   ```

2. (Opcional) `cp .env.example .env` y define `VITE_API_URL` si el API **no** está en `http://127.0.0.1:8000`.

3. Arranca el **backend** en otra terminal (puerto **8000** con `backend/.env` listo). Ver README en la raíz del repo.

4. Frontend:

   ```bash
   npm run dev
   ```

5. Abre **http://localhost:5173**. El navegador llamará al API en **8000** (CORS); el origen **5173** debe estar en `CORS_ORIGINS` del backend.

### Variables de entorno (`frontend/.env`)

| Variable | Descripción |
|----------|-------------|
| `VITE_API_URL` | URL base del API **sin** barra final (ej. `http://127.0.0.1:8000`). Si no existe, en `npm run dev` se usa `http://127.0.0.1:8000`. |

La lógica está en `src/lib/api.ts` (funciones `apiUrl` y `wsUrl`).

### Scripts

| Comando | Descripción |
|---------|-------------|
| `npm run dev` | Desarrollo con HMR. |
| `npm run build` | Genera `dist/`. Para API en **otro dominio**, define `VITE_API_URL` en el entorno antes del build. |
| `npm run preview` | Sirve `dist/` en local; si el build usa el mismo origen por defecto, ajusta `VITE_API_URL` al probar contra un API remoto. |

## Producción

### Build

```bash
cd frontend
npm ci   # o npm install
# Si el API público no es el mismo origen que la web, por ejemplo:
# export VITE_API_URL=https://api.tu-dominio.com
npm run build
```

Salida: **`frontend/dist/`**.

Si la SPA y el API comparten el mismo dominio (p. ej. FastAPI sirve `dist/` o Nginx unifica `/` y `/api`), puedes **omitir** `VITE_API_URL` en el build: en producción el cliente usa `window.location.origin` como base cuando la variable no está definida.

Si el frontend está en un dominio distinto al del API, **define `VITE_API_URL` al construir** y mantén CORS en el backend.

### WebSocket

Las URLs `ws://` / `wss://` se derivan de `VITE_API_URL` (mismo host que el HTTP). El proxy inverso debe permitir **Upgrade** en `/api/ws/chat`.

## Estructura relevante

- `src/App.tsx` — chat, quick replies, Markdown, WebSocket.
- `src/lib/api.ts` — base URL del API y construcción de URLs HTTP/WS.
- `src/index.css` — Tailwind v4.

Documentación del backend y despliegue conjunto: **`README.md` en la raíz del repositorio**.
