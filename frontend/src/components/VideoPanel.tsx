import type { RefObject } from 'react'
import type { ConversationPhase } from '../protocol/socket-protocol'
import { ConversationStatusIndicator } from './ConversationStatusIndicator'

interface VideoPanelProps {
  videoRef: RefObject<HTMLVideoElement | null>
  isActive: boolean
  phase: ConversationPhase
  sessionId: string | null
  audioLevel: number
}

export function VideoPanel({ videoRef, isActive, phase, sessionId, audioLevel }: VideoPanelProps) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Live Camera</h2>
        {sessionId && (
          <span className="badge badge-sm badge-gray header-session">
            {sessionId.slice(0, 8)}
          </span>
        )}
        <ConversationStatusIndicator phase={phase} audioLevel={audioLevel} />
      </div>
      <div className="video-shell">
        <video ref={videoRef} autoPlay muted playsInline className="video" />
        {!isActive && <div className="video-overlay">Camera preview will appear here</div>}
      </div>
    </section>
  )
}
