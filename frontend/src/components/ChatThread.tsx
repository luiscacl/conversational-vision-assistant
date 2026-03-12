import { useEffect, useRef } from 'react'
import { Clock, AlertTriangle } from 'lucide-react'
import type { ChatMessage, PipelineErrorPayload } from '../types'

interface ChatThreadProps {
  messages: ChatMessage[]
  lastError: PipelineErrorPayload | null
}

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString(undefined, {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return ''
  }
}

function relativeTime(iso: string): string {
  const seconds = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
  if (seconds < 5) return 'just now'
  if (seconds < 60) return `${seconds}s ago`
  const minutes = Math.floor(seconds / 60)
  return `${minutes}m ago`
}

export function ChatThread({ messages, lastError }: ChatThreadProps) {
  const threadRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = threadRef.current
    if (!el) return
    el.scrollTop = el.scrollHeight
  }, [messages, lastError])

  return (
    <section className="panel thread-panel">
      <div className="panel-header">
        <h2>Conversation</h2>
        {messages.length > 0 && (
          <span className="badge badge-sm badge-gray">{messages.length} messages</span>
        )}
      </div>
      <div ref={threadRef} className="thread">
        {messages.length === 0 && !lastError ? (
          <div className="empty-state">
            Start the conversation, ask a question, and the transcript plus the assistant response will show up here.
          </div>
        ) : (
          <>
            {messages.map((message) => {
              const meta = message.metadata ?? {}
              const turnId = typeof meta.turnId === 'string' ? meta.turnId : null
              const transcriptionMs = typeof meta.transcriptionMs === 'number' ? meta.transcriptionMs : null
              const visionMs = typeof meta.visionMs === 'number' ? meta.visionMs : null

              return (
                <article key={message.id} className={`bubble bubble-${message.role}`}>
                  <div className="bubble-header">
                    <span className="bubble-role">{message.role === 'user' ? 'You' : 'Assistant'}</span>
                    <span className="bubble-time" title={message.createdAt}>
                      <Clock size={10} /> {formatTime(message.createdAt)}
                    </span>
                  </div>
                  <p>{message.text}</p>
                  {(turnId || transcriptionMs != null || visionMs != null) && (
                    <div className="bubble-meta">
                      {turnId && <span className="bubble-meta-item">turn:{turnId.slice(0, 8)}</span>}
                      {transcriptionMs != null && <span className="bubble-meta-item">stt:{transcriptionMs.toFixed(0)}ms</span>}
                      {visionMs != null && <span className="bubble-meta-item">vis:{visionMs.toFixed(0)}ms</span>}
                    </div>
                  )}
                </article>
              )
            })}

            {lastError && (
              <div className="bubble bubble-error">
                <div className="bubble-header">
                  <span className="bubble-role">
                    <AlertTriangle size={12} /> Pipeline Error
                  </span>
                  <span className="bubble-time">{relativeTime(new Date().toISOString())}</span>
                </div>
                <p>{lastError.message}</p>
                <div className="bubble-meta">
                  <span className="badge badge-sm badge-red">{lastError.step}</span>
                  <span className="bubble-meta-item">{lastError.code}</span>
                  {lastError.retryable && <span className="badge badge-sm badge-amber">retryable</span>}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  )
}
