import { PIPELINE_STEP } from '../protocol/socket-protocol'
import type { AssistantMetrics, PipelineStepState, PipelineErrorPayload } from '../types'

export const DASHBOARD_STEPS: { step: string; label: string; metricsKey?: keyof AssistantMetrics }[] = [
  { step: PIPELINE_STEP.AudioCapture, label: 'Audio Capture', metricsKey: 'audioPreparationMs' },
  { step: PIPELINE_STEP.SpeechDetection, label: 'Speech Detection' },
  { step: PIPELINE_STEP.Transcription, label: 'Transcription', metricsKey: 'transcriptionMs' },
  { step: PIPELINE_STEP.VideoCapture, label: 'Frame Capture', metricsKey: 'frameRetrievalMs' },
  { step: PIPELINE_STEP.Vision, label: 'Vision Processing', metricsKey: 'visionMs' },
  { step: PIPELINE_STEP.ResponseDelivery, label: 'Response Delivery', metricsKey: 'responseDeliveryMs' },
]

export function formatLatency(ms: number | undefined): string {
  if (ms == null) return '—'
  return `${ms.toFixed(0)} ms`
}

export function getHealthBadgeClass(status: string): string {
  if (status === 'healthy') return 'badge-green'
  if (status === 'degraded' || status === 'stub') return 'badge-amber'
  if (status === 'down' || status === 'unhealthy' || status === 'unreachable') return 'badge-red'
  return 'badge-gray'
}

export function getStepBadgeClass(status: PipelineStepState['status']): string {
  if (status === 'success') return 'badge-green'
  if (status === 'active') return 'badge-amber'
  if (status === 'failed') return 'badge-red'
  return 'badge-gray'
}

export function getErrorDisplay(err: PipelineErrorPayload): { step: string; code: string; message: string } {
  return {
    step: err.step,
    code: err.code,
    message: err.message,
  }
}
