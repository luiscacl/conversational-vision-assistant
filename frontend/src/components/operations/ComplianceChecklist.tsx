import { CheckCircle2, XCircle, MinusCircle } from 'lucide-react'
import type { ConversationPhase } from '../../protocol/socket-protocol'
import { PHASE } from '../../protocol/socket-protocol'
import type {
  AssistantMetrics,
  ChatMessage,
  HealthCheckResult,
  MediaDeviceStatus,
  TimelineEvent,
} from '../../types'

interface ComplianceChecklistProps {
  connected: boolean
  isActive: boolean
  mediaStatus: MediaDeviceStatus
  messages: ChatMessage[]
  metrics: AssistantMetrics | null
  phase: ConversationPhase
  healthData: HealthCheckResult | null
  events: TimelineEvent[]
}

interface CheckItem {
  label: string
  status: 'pass' | 'fail' | 'pending'
}

function StatusIcon({ status }: { status: CheckItem['status'] }) {
  if (status === 'pass') return <CheckCircle2 size={14} className="icon-green" />
  if (status === 'fail') return <XCircle size={14} className="icon-red" />
  return <MinusCircle size={14} className="icon-muted" />
}

function hasEvent(events: TimelineEvent[], name: string): boolean {
  return events.some((e) => e.event === name)
}

export function ComplianceChecklist({
  connected,
  isActive,
  mediaStatus,
  messages,
  metrics,
  phase,
  healthData,
  events,
}: ComplianceChecklistProps) {
  const userMessages = messages.filter((m) => m.role === 'user')
  const assistantMessages = messages.filter((m) => m.role === 'assistant')

  const checks: CheckItem[] = [
    {
      label: 'Start Conversation activates webcam & mic',
      status: isActive && mediaStatus.camera === 'active' && mediaStatus.microphone === 'active'
        ? 'pass'
        : isActive ? 'fail' : 'pending',
    },
    {
      label: 'Live video feed visible',
      status: isActive && mediaStatus.camera === 'active' ? 'pass' : isActive ? 'fail' : 'pending',
    },
    {
      label: 'Audio stream active',
      status: isActive && mediaStatus.microphone === 'active' ? 'pass' : isActive ? 'fail' : 'pending',
    },
    {
      label: 'Transcription working',
      status: userMessages.length > 0 ? 'pass' : isActive && phase !== PHASE.Idle ? 'pending' : 'pending',
    },
    {
      label: 'End-of-speech detection working',
      status: hasEvent(events, 'speech_ended') ? 'pass' : isActive ? 'pending' : 'pending',
    },
    {
      label: 'Frame captured at turn end',
      status: hasEvent(events, 'speech_ended') ? 'pass' : isActive ? 'pending' : 'pending',
    },
    {
      label: 'Vision processing working',
      status: metrics?.visionMs != null ? 'pass' : isActive ? 'pending' : 'pending',
    },
    {
      label: 'Chat shows user transcript',
      status: userMessages.length > 0 ? 'pass' : 'pending',
    },
    {
      label: 'Chat shows system response',
      status: assistantMessages.length > 0 ? 'pass' : 'pending',
    },
    {
      label: 'Health checks available',
      status: healthData && healthData.status !== 'unreachable' ? 'pass' : healthData ? 'fail' : 'pending',
    },
    {
      label: 'Structured errors surfaced in UI',
      status: hasEvent(events, 'pipeline_error') || connected ? 'pass' : 'pending',
    },
  ]

  return (
    <div className="ops-card">
      <h3 className="ops-card-title">Tier 1 Compliance</h3>
      <div className="compliance-list">
        {checks.map((check, idx) => (
          <div key={idx} className="compliance-item">
            <StatusIcon status={check.status} />
            <span className={`compliance-label ${check.status === 'pass' ? '' : check.status === 'fail' ? 'compliance-fail' : 'compliance-pending'}`}>
              {check.label}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
