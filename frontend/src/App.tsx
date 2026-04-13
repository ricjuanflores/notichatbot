import { Loader2, Send } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import { apiUrl, wsUrl } from './lib/api'
import { cn } from './lib/utils'

type Role = 'user' | 'assistant' | 'system'

type ChatMessage = {
  id: string
  role: Role
  content: string
}

type WsPayload =
  | { type: 'thread'; thread_id: string }
  | { type: 'reporter_status'; node: string; label: string; done: boolean }
  | {
      type: 'result'
      anchor_speech: string
      suggested_questions: string[]
      raw_data_summary: Record<string, unknown>
      thread_id: string
    }
  | { type: 'error'; detail: string }

const THREAD_KEY = 'noticiero_thread_id'

function uid() {
  return crypto.randomUUID()
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [threadId, setThreadId] = useState(() => localStorage.getItem(THREAD_KEY) || '')
  const [loading, setLoading] = useState(false)
  const [statusLines, setStatusLines] = useState<string[]>([])
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, statusLines, loading])

  const persistThread = useCallback((tid: string) => {
    setThreadId(tid)
    localStorage.setItem(THREAD_KEY, tid)
  }, [])

  const sendViaRest = useCallback(
    async (text: string) => {
      const res = await fetch(apiUrl('/api/chat'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          thread_id: threadId || undefined,
        }),
      })
      if (!res.ok) {
        const err = await res.text()
        throw new Error(err || res.statusText)
      }
      const data = await res.json()
      persistThread(data.thread_id)
      setSuggestions(data.suggested_questions || [])
      setMessages((m) => [
        ...m,
        {
          id: uid(),
          role: 'assistant',
          content: data.anchor_speech || '',
        },
      ])
    },
    [threadId, persistThread],
  )

  const sendViaWs = useCallback(
    (text: string) =>
      new Promise<void>((resolve, reject) => {
        const ws = new WebSocket(wsUrl('/api/ws/chat'))
        const lines: string[] = []
        let finished = false

        const done = () => {
          finished = true
        }

        ws.onopen = () => {
          ws.send(
            JSON.stringify({
              message: text,
              thread_id: threadId || undefined,
            }),
          )
        }

        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data) as WsPayload
            if (msg.type === 'thread') {
              persistThread(msg.thread_id)
            }
            if (msg.type === 'reporter_status' && msg.done) {
              lines.push(msg.label)
              setStatusLines([...lines])
            }
            if (msg.type === 'result') {
              done()
              setSuggestions(msg.suggested_questions || [])
              setMessages((m) => [
                ...m,
                {
                  id: uid(),
                  role: 'assistant',
                  content: msg.anchor_speech || '',
                },
              ])
              ws.close()
              resolve()
            }
            if (msg.type === 'error') {
              done()
              ws.close()
              reject(new Error(msg.detail))
            }
          } catch (e) {
            done()
            ws.close()
            reject(e)
          }
        }

        ws.onerror = () => {
          done()
          reject(new Error('WebSocket error'))
        }

        ws.onclose = () => {
          if (!finished) {
            reject(new Error('Conexión WebSocket cerrada antes de tiempo'))
          }
        }
      }),
    [threadId, persistThread],
  )

  const sendMessage = async (raw: string) => {
    const text = raw.trim()
    if (!text || loading) return
    setLoading(true)
    setStatusLines([])
    setSuggestions([])
    setMessages((m) => [...m, { id: uid(), role: 'user', content: text }])
    setInput('')

    try {
      await sendViaWs(text)
    } catch {
      try {
        await sendViaRest(text)
        setStatusLines([])
      } catch (e) {
        const detail = e instanceof Error ? e.message : 'Error desconocido'
        setMessages((m) => [
          ...m,
          { id: uid(), role: 'system', content: `No se pudo completar la solicitud: ${detail}` },
        ])
      }
    } finally {
      setLoading(false)
      setStatusLines([])
    }
  }

  return (
    <div className="flex min-h-svh flex-col bg-[var(--chat-bg)]">
      <header className="border-b border-[var(--chat-border)] bg-[var(--chat-surface)]/80 px-4 py-3 backdrop-blur">
        <div className="mx-auto flex max-w-3xl flex-col gap-0.5">
          <h1 className="text-lg font-semibold tracking-tight text-sky-300">Allsavfe News — Agente Noticiero</h1>
          <p className="text-xs text-slate-400">
            Consultas en lenguaje natural · Fuentes en paralelo (NewsAPI + GNews) · Sugerencias contextuales
          </p>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-3 py-4">
        <div className="flex-1 space-y-3 overflow-y-auto pb-28">
          {messages.length === 0 && (
            <p className="rounded-xl border border-dashed border-[var(--chat-border)] bg-[var(--chat-surface)]/40 p-4 text-sm text-slate-400">
              Escribe un tema (por ejemplo: «impacto de la IA en la moda»). Los reporteros buscarán titulares en paralelo y el
              presentador te narrará el informativo.
            </p>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={cn(
                'flex',
                m.role === 'user' ? 'justify-end' : m.role === 'system' ? 'justify-center' : 'justify-start',
              )}
            >
              <div
                className={cn(
                  'max-w-[92%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-lg',
                  m.role === 'user' && 'bg-[var(--chat-user)] text-slate-100',
                  m.role === 'assistant' && 'bg-[var(--chat-bot)] text-slate-100 ring-1 ring-[var(--chat-border)]',
                  m.role === 'system' && 'bg-amber-950/40 text-amber-100 ring-1 ring-amber-800/60',
                )}
              >
                {m.role === 'assistant' ? (
                  <div className="prose-chat prose-invert max-w-none text-[0.95rem]">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                  </div>
                ) : (
                  <p className="whitespace-pre-wrap">{m.content}</p>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="max-w-[92%] rounded-2xl bg-[var(--chat-bot)] px-4 py-3 text-sm text-slate-300 ring-1 ring-[var(--chat-border)]">
                <div className="mb-2 flex items-center gap-2 text-sky-300">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Reporteros en el campo…</span>
                </div>
                {statusLines.length > 0 ? (
                  <ul className="space-y-1 text-xs text-slate-400">
                    {statusLines.map((line, i) => (
                      <li key={`${line}-${i}`}>✅ {line}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-slate-500">Conectando con la redacción…</p>
                )}
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </main>

      <div className="fixed bottom-0 left-0 right-0 border-t border-[var(--chat-border)] bg-[var(--chat-bg)]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
        <div className="mx-auto max-w-3xl px-3 pb-3 pt-2">
          {suggestions.length > 0 && (
            <div className="mb-2 flex flex-wrap gap-2">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={loading}
                  onClick={() => void sendMessage(q)}
                  className="rounded-full border border-sky-700/60 bg-sky-950/40 px-3 py-1.5 text-left text-xs text-sky-100 transition hover:bg-sky-900/60 disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          )}
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              void sendMessage(input)
            }}
          >
            <input
              className="min-h-11 flex-1 rounded-xl border border-[var(--chat-border)] bg-[var(--chat-surface)] px-3 text-sm text-slate-100 outline-none ring-sky-500/30 placeholder:text-slate-500 focus:ring-2"
              placeholder="Pregunta al noticiero…"
              value={input}
              disabled={loading}
              onChange={(e) => setInput(e.target.value)}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl bg-sky-600 text-white shadow-md transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-40"
              aria-label="Enviar"
            >
              <Send className="h-5 w-5" />
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
