import type { ConversationPhase } from '../../protocol/socket-protocol'
import type {
  AssistantMetrics,
  ChatMessage,
  HealthCheckResult,
  MediaDeviceStatus,
  PipelineErrorPayload,
  PipelineStepState,
  TimelineEvent,
} from '../../types'
import type { TTSStatus } from '../../hooks/useTTS'

import { SessionMetricsCard } from './SessionMetricsCard'
import { PipelineStepStatus } from './PipelineStepStatus'
import { HealthStatusPanel } from './HealthStatusPanel'
import { LatencySummary } from './LatencySummary'
import { RecentErrorsPanel } from './RecentErrorsPanel'
import { Tier2StatusCard } from './Tier2StatusCard'
import { ComplianceChecklist } from './ComplianceChecklist'
import { EventTimeline } from './EventTimeline'

interface OperationsPanelProps {
  sessionId: string | null
  connected: boolean
  phase: ConversationPhase
  isActive: boolean
  mediaStatus: MediaDeviceStatus
  sessionStartedAt: string | null
  turnCount: number
  failedTurnCount: number
  events: TimelineEvent[]
  errorHistory: PipelineErrorPayload[]
  metrics: AssistantMetrics | null
  messages: ChatMessage[]
  healthData: HealthCheckResult | null
  lastCheckedAt: string | null
  pipelineSteps: PipelineStepState[]
  ttsStatus: TTSStatus
  ttsEnabled: boolean
  memoryUsedLastTurn: boolean | null
}

export function OperationsPanel({
  sessionId,
  connected,
  phase,
  isActive,
  mediaStatus,
  sessionStartedAt,
  turnCount,
  failedTurnCount,
  events,
  errorHistory,
  metrics,
  messages,
  healthData,
  lastCheckedAt,
  pipelineSteps,
  ttsStatus,
  ttsEnabled,
  memoryUsedLastTurn,
}: OperationsPanelProps) {
  const memoryAvailable = messages.length > 2

  return (
    <aside className="ops-sidebar">
      <div className="ops-scroll">
        <SessionMetricsCard
          sessionId={sessionId}
          connected={connected}
          phase={phase}
          mediaStatus={mediaStatus}
          sessionStartedAt={sessionStartedAt}
          turnCount={turnCount}
          failedTurnCount={failedTurnCount}
          events={events}
          backendStatus={healthData?.status ?? null}
        />

        <PipelineStepStatus steps={pipelineSteps} />

        <HealthStatusPanel healthData={healthData} lastCheckedAt={lastCheckedAt} />

        <LatencySummary metrics={metrics} />

        <Tier2StatusCard
          ttsStatus={ttsStatus}
          ttsEnabled={ttsEnabled}
          memoryUsedLastTurn={memoryUsedLastTurn}
          memoryAvailable={memoryAvailable}
        />

        <RecentErrorsPanel errors={errorHistory} />

        <ComplianceChecklist
          connected={connected}
          isActive={isActive}
          mediaStatus={mediaStatus}
          messages={messages}
          metrics={metrics}
          phase={phase}
          healthData={healthData}
          events={events}
        />

        <EventTimeline events={events} />
      </div>
    </aside>
  )
}
