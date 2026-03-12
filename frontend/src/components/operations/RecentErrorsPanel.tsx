import { AlertTriangle } from 'lucide-react'
import type { PipelineErrorPayload } from '../../types'
import { getErrorDisplay } from '../../adapters/dashboardSelectors'

interface RecentErrorsPanelProps {
  errors: PipelineErrorPayload[]
}

export function RecentErrorsPanel({ errors }: RecentErrorsPanelProps) {
  return (
    <div className="ops-card">
      <h3 className="ops-card-title">
        <AlertTriangle size={14} /> Recent Errors
      </h3>

      {errors.length === 0 ? (
        <div className="ops-empty">No recent pipeline errors</div>
      ) : (
        <div className="errors-list">
          {errors.slice(-5).reverse().map((err, idx) => {
            const { step, code, message } = getErrorDisplay(err)
            return (
              <div key={idx} className="error-row">
                <div className="error-row-header">
                  <span className="badge badge-sm badge-red">{step}</span>
                  <span className="error-code">{code}</span>
                  {err.retryable && <span className="badge badge-sm badge-amber">retryable</span>}
                </div>
                <div className="error-message">{message}</div>
                {err.turnId && <div className="error-meta">Turn: {err.turnId.slice(0, 8)}</div>}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
