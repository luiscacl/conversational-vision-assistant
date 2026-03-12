import {
  Circle, CheckCircle2, XCircle, Loader2, MinusCircle,
} from 'lucide-react'
import type { PipelineStepState } from '../../types'
import { getStepBadgeClass, formatLatency } from '../../adapters/dashboardSelectors'

interface PipelineStepStatusProps {
  steps: PipelineStepState[]
}

function StepIcon({ status }: { status: PipelineStepState['status'] }) {
  switch (status) {
    case 'success':
      return <CheckCircle2 size={16} className="icon-green" />
    case 'active':
      return <Loader2 size={16} className="icon-amber step-spin" />
    case 'failed':
      return <XCircle size={16} className="icon-red" />
    case 'skipped':
      return <MinusCircle size={16} className="icon-muted" />
    default:
      return <Circle size={16} className="icon-muted" />
  }
}

export function PipelineStepStatus({ steps }: PipelineStepStatusProps) {
  if (steps.length === 0) {
    return (
      <div className="ops-card">
        <h3 className="ops-card-title">Pipeline</h3>
        <div className="ops-empty">No pipeline steps</div>
      </div>
    )
  }

  return (
    <div className="ops-card">
      <h3 className="ops-card-title">Pipeline</h3>
      <div className="pipeline-steps">
        {steps.map((step, idx) => (
          <div key={step.step} className="pipeline-step">
            <div className="pipeline-connector">
              <StepIcon status={step.status} />
              {idx < steps.length - 1 && (
                <div className={`pipeline-line ${step.status === 'success' ? 'pipeline-line-done' : ''}`} />
              )}
            </div>
            <div className="pipeline-content">
              <span className="pipeline-label">{step.label}</span>
              <span className={`badge badge-sm ${getStepBadgeClass(step.status)}`}>{step.status}</span>
              {step.latencyMs != null && (
                <span className="pipeline-latency">{formatLatency(step.latencyMs)}</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
