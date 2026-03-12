import {
  Wifi, WifiOff, Camera, Mic, Clock, Hash,
  Activity, Server, BarChart3,
} from 'lucide-react'
import { PHASE, type ConversationPhase } from '../../protocol/socket-protocol'
import type { MediaDeviceStatus, TimelineEvent } from '../../types'

const PHASE_LABELS: Record<string, string> = {
  [PHASE.Idle]: 'Idle',
  [PHASE.Connecting]: 'Connecting',
  [PHASE.Listening]: 'Listening',
  [PHASE.Transcribing]: 'Transcribing',
  [PHASE.Analyzing]: 'Analyzing',
  [PHASE.Error]: 'Error',
}

function formatUptime(startIso: string): string {
  const seconds = Math.floor((Date.now() - new Date(startIso).getTime()) / 1000)
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${minutes}m ${secs}s`
}

function phaseColor(phase: ConversationPhase): string {
  if (phase === PHASE.Listening) return 'badge-green'
  if (phase === PHASE.Error) return 'badge-red'
  if (phase === PHASE.Idle) return 'badge-gray'
  return 'badge-amber'
}

interface SessionMetricsCardProps {
  sessionId: string | null
  connected: boolean
  phase: ConversationPhase
  mediaStatus: MediaDeviceStatus
  sessionStartedAt: string | null
  turnCount: number
  failedTurnCount: number
  events: TimelineEvent[]
  backendStatus: string | null
}

function getBackendBadgeClass(status: string | null): string {
  if (status === 'healthy') return 'badge-green'
  if (status === 'degraded' || status === 'stub') return 'badge-amber'
  if (status === 'down' || status === 'unhealthy' || status === 'unreachable') return 'badge-red'
  return 'badge-gray'
}

export function SessionMetricsCard({
  sessionId,
  connected,
  phase,
  mediaStatus,
  sessionStartedAt,
  turnCount,
  failedTurnCount,
  events,
  backendStatus,
}: SessionMetricsCardProps) {
  const lastEvent = events.length > 0 ? events[events.length - 1] : null
  const total = turnCount + failedTurnCount
  const successRate = total > 0 ? Math.round((turnCount / total) * 100) : null

  return (
    <div className="ops-card">
      <h3 className="ops-card-title">Session & Metrics</h3>

      <div className="ops-row">
        {connected ? <Wifi size={14} className="icon-green" /> : <WifiOff size={14} className="icon-red" />}
        <span className="ops-label">WebSocket</span>
        <span className={`badge ${connected ? 'badge-green' : 'badge-red'}`}>
          {connected ? 'Connected' : 'Disconnected'}
        </span>
      </div>

      <div className="ops-row">
        <Activity size={14} className="icon-muted" />
        <span className="ops-label">Phase</span>
        <span className={`badge ${phaseColor(phase)}`}>
          {PHASE_LABELS[phase] ?? phase}
        </span>
      </div>

      <div className="ops-row">
        <Camera size={14} className={mediaStatus.camera === 'active' ? 'icon-green' : 'icon-muted'} />
        <span className="ops-label">Camera</span>
        <span className={`badge ${mediaStatus.camera === 'active' ? 'badge-green' : 'badge-gray'}`}>
          {mediaStatus.camera}
        </span>
      </div>

      <div className="ops-row">
        <Mic size={14} className={mediaStatus.microphone === 'active' ? 'icon-green' : 'icon-muted'} />
        <span className="ops-label">Microphone</span>
        <span className={`badge ${mediaStatus.microphone === 'active' ? 'badge-green' : 'badge-gray'}`}>
          {mediaStatus.microphone}
        </span>
      </div>

      <div className="ops-row">
        <Server size={14} className="icon-muted" />
        <span className="ops-label">Backend</span>
        <span className={`badge ${getBackendBadgeClass(backendStatus)}`}>
          {backendStatus ?? 'unknown'}
        </span>
      </div>

      <div className="ops-row">
        <Hash size={14} className="icon-muted" />
        <span className="ops-label">Session</span>
        <span className="ops-value ops-mono">{sessionId ? sessionId.slice(0, 8) : '—'}</span>
      </div>

      <div className="ops-row">
        <Clock size={14} className="icon-muted" />
        <span className="ops-label">Uptime</span>
        <span className="ops-value">{sessionStartedAt ? formatUptime(sessionStartedAt) : '—'}</span>
      </div>

      <div className="ops-divider" />

      <div className="ops-row">
        <BarChart3 size={14} className="icon-muted" />
        <span className="ops-label">Turns completed</span>
        <span className="ops-value">{turnCount}</span>
      </div>
      <div className="ops-row">
        <BarChart3 size={14} className="icon-muted" />
        <span className="ops-label">Turns failed</span>
        <span className="ops-value">{failedTurnCount}</span>
      </div>
      {successRate !== null && (
        <div className="ops-row">
          <span className="ops-label">Success rate</span>
          <span className={`badge ${successRate >= 80 ? 'badge-green' : successRate >= 50 ? 'badge-amber' : 'badge-red'}`}>
            {successRate}%
          </span>
        </div>
      )}

      {lastEvent && (
        <div className="ops-row ops-row-last-event">
          <span className="ops-label">Last event</span>
          <span className="ops-value ops-mono ops-truncate">{lastEvent.event}</span>
        </div>
      )}
    </div>
  )
}
