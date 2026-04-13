/**
 * URL base del backend FastAPI (sin barra final).
 * - `VITE_API_URL` en `frontend/.env` (local) o al hacer `npm run build` (producción).
 * - Si no está definida: en `vite dev` se usa `http://127.0.0.1:8000`; en build servido en el mismo
 *   dominio que el API, se usa `window.location.origin`.
 */
function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_URL?.trim()
  if (raw) return raw.replace(/\/$/, '')
  if (import.meta.env.DEV) return 'http://127.0.0.1:8000'
  if (typeof window !== 'undefined') return window.location.origin
  return 'http://127.0.0.1:8000'
}

export function apiUrl(path: string): string {
  const base = getApiBaseUrl()
  const p = path.startsWith('/') ? path : `/${path}`
  return `${base}${p}`
}

/** Construye ws:// o wss:// a partir de la misma base que el API. */
export function wsUrl(path: string): string {
  const base = getApiBaseUrl()
  const u = new URL(base.includes('://') ? base : `http://${base}`)
  u.protocol = u.protocol === 'https:' ? 'wss:' : 'ws:'
  const p = path.startsWith('/') ? path : `/${path}`
  return `${u.origin}${p}`
}
