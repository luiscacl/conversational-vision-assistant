import type { AssistantMetrics, PipelineErrorPayload } from '../types'

type RawPayload = Record<string, unknown>

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null
}

export function normalizeAssistantMessage(payload: RawPayload): {
  message: Record<string, unknown> | null
  metrics: AssistantMetrics | null
  memoryUsed: boolean
} {
  const message = isObject(payload.message) ? payload.message : null
  const rawMetrics = isObject(payload.metrics) ? payload.metrics : null

  const metrics: AssistantMetrics | null = rawMetrics
    ? {
        audioPreparationMs: typeof rawMetrics.audioPreparationMs === 'number' ? rawMetrics.audioPreparationMs : undefined,
        transcriptionMs: typeof rawMetrics.transcriptionMs === 'number' ? rawMetrics.transcriptionMs : undefined,
        frameRetrievalMs: typeof rawMetrics.frameRetrievalMs === 'number' ? rawMetrics.frameRetrievalMs : undefined,
        visionMs: typeof rawMetrics.visionMs === 'number' ? rawMetrics.visionMs : undefined,
        responseCompositionMs: typeof rawMetrics.responseCompositionMs === 'number' ? rawMetrics.responseCompositionMs : undefined,
        responseDeliveryMs: typeof rawMetrics.responseDeliveryMs === 'number' ? rawMetrics.responseDeliveryMs : undefined,
        totalMs: typeof rawMetrics.totalMs === 'number' ? rawMetrics.totalMs : undefined,
      }
    : null

  const memoryUsed = Boolean(payload.memoryUsed)

  return { message, metrics, memoryUsed }
}

export function normalizePipelineError(payload: RawPayload): PipelineErrorPayload {
  return {
    step: String(payload.step ?? 'connection'),
    code: String(payload.code ?? 'unknown_error'),
    message: String(payload.message ?? 'An unexpected error occurred.'),
    retryable: Boolean(payload.retryable ?? false),
    sessionId: typeof payload.sessionId === 'string' ? payload.sessionId : undefined,
    turnId: typeof payload.turnId === 'string' ? payload.turnId : undefined,
  }
}

export function normalizeStatus(payload: RawPayload): string | null {
  return typeof payload.phase === 'string' ? payload.phase : null
}

export function normalizeSessionReady(payload: RawPayload): string | null {
  const id = payload.sessionId
  return typeof id === 'string' || typeof id === 'number' ? String(id) : null
}
