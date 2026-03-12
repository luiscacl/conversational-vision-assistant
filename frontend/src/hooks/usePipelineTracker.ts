import { useMemo, useRef } from 'react'
import { PIPELINE_STEP } from '../protocol/socket-protocol'
import type { ConversationPhase } from '../protocol/socket-protocol'
import { PHASE } from '../protocol/socket-protocol'
import { DASHBOARD_STEPS } from '../adapters/dashboardSelectors'
import type { AssistantMetrics, PipelineStepState, TimelineEvent } from '../types'

type StepStatus = PipelineStepState['status']

function deriveStatuses(phase: ConversationPhase, events: TimelineEvent[]): Record<string, StepStatus> {
  const map: Record<string, StepStatus> = {}
  for (const def of DASHBOARD_STEPS) {
    map[def.step] = 'pending'
  }

  if (phase === PHASE.Idle || phase === PHASE.Connecting) return map

  if (phase === PHASE.Listening) {
    map[PIPELINE_STEP.AudioCapture] = 'active'
    return map
  }

  const hasSpeechEnded = events.some((e) => e.event === 'speech_ended')

  if (phase === PHASE.Transcribing) {
    map[PIPELINE_STEP.AudioCapture] = 'success'
    map[PIPELINE_STEP.SpeechDetection] = hasSpeechEnded ? 'success' : 'active'
    map[PIPELINE_STEP.Transcription] = 'active'
    return map
  }

  if (phase === PHASE.Analyzing) {
    map[PIPELINE_STEP.AudioCapture] = 'success'
    map[PIPELINE_STEP.SpeechDetection] = hasSpeechEnded ? 'success' : 'active'
    map[PIPELINE_STEP.Transcription] = 'success'
    map[PIPELINE_STEP.VideoCapture] = 'success'
    map[PIPELINE_STEP.Vision] = 'active'
    return map
  }

  if (phase === PHASE.Error) {
    map[PIPELINE_STEP.AudioCapture] = 'success'
    return map
  }

  return map
}

function hasEventType(events: TimelineEvent[], eventName: string): boolean {
  return events.some((e) => e.event === eventName)
}

export function usePipelineTracker(
  phase: ConversationPhase,
  events: TimelineEvent[],
  metrics: AssistantMetrics | null,
) {
  const turnKeyRef = useRef(0)
  const prevPhaseRef = useRef(phase)

  if (prevPhaseRef.current === PHASE.Listening && phase !== PHASE.Listening && phase !== PHASE.Idle) {
    turnKeyRef.current += 1
  }
  if (prevPhaseRef.current !== PHASE.Idle && phase === PHASE.Listening) {
    turnKeyRef.current += 1
  }
  prevPhaseRef.current = phase

  const steps = useMemo((): PipelineStepState[] => {
    const statuses = deriveStatuses(phase, events)

    const completed = hasEventType(events, 'assistant_response_sent')
    if (completed) {
      for (const key of Object.keys(statuses)) {
        statuses[key] = 'success'
      }
    }

    const hasFailed = hasEventType(events, 'pipeline_error')
    if (hasFailed && phase === PHASE.Error) {
      const lastError = [...events].reverse().find((e) => e.event === 'pipeline_error')
      if (lastError?.step) {
        const failedStep = Object.keys(statuses).find(
          (k) => k === lastError.step || lastError.step?.includes(k)
        )
        if (failedStep) {
          statuses[failedStep] = 'failed'
        }
      }
    }

    return DASHBOARD_STEPS.map((def) => {
      const state: PipelineStepState = {
        step: def.step,
        label: def.label,
        status: statuses[def.step],
      }

      if (metrics && def.metricsKey && statuses[def.step] === 'success') {
        const val = metrics[def.metricsKey]
        if (typeof val === 'number') state.latencyMs = val
      }

      return state
    })

  }, [phase, events.length, metrics, turnKeyRef.current])

  return steps
}
