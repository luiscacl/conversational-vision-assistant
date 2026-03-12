export type { ConversationPhase } from './protocol/socket-protocol'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  createdAt: string
  metadata?: Record<string, unknown>
}

export interface PipelineErrorPayload {
  step: string
  code: string
  message: string
  retryable: boolean
  sessionId?: string
  turnId?: string
}

export interface AssistantMetrics {
  audioPreparationMs?: number
  transcriptionMs?: number
  frameRetrievalMs?: number
  visionMs?: number
  responseCompositionMs?: number
  responseDeliveryMs?: number
  totalMs?: number
}

export interface TimelineEvent {
  id: string
  timestamp: string
  event: string
  step?: string
  detail?: string
  level: 'info' | 'warning' | 'error' | 'success'
}

export interface PipelineStepState {
  step: string
  label: string
  status: 'pending' | 'active' | 'success' | 'failed' | 'skipped'
  startedAt?: number
  endedAt?: number
  latencyMs?: number
  detail?: string
}

export interface HealthComponent {
  name: string
  status: 'healthy' | 'degraded' | 'down' | 'unconfigured' | 'unhealthy' | 'stub'
  latencyMs?: number
  message?: string
  details?: Record<string, unknown>
}

export interface HealthCheckResult {
  status: string
  components: Record<string, HealthComponent>
  checkedAt: string
}

export interface MediaDeviceStatus {
  camera: 'active' | 'inactive' | 'error'
  microphone: 'active' | 'inactive' | 'error'
}
