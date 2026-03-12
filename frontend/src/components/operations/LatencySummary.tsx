import { Timer } from 'lucide-react'
import type { AssistantMetrics } from '../../types'
import { DASHBOARD_STEPS, formatLatency } from '../../adapters/dashboardSelectors'

interface LatencySummaryProps {
  metrics: AssistantMetrics | null
}

export function LatencySummary({ metrics }: LatencySummaryProps) {
  const items = DASHBOARD_STEPS.filter((d) => d.metricsKey).map((def) => ({
    label: def.label,
    value: metrics ? metrics[def.metricsKey!] : undefined,
  }))

  const totalMs = metrics?.totalMs

  return (
    <div className="ops-card">
      <h3 className="ops-card-title">
        <Timer size={14} /> Latency Summary
      </h3>

      {items.length === 0 ? (
        <div className="ops-empty">No latency data yet</div>
      ) : (
        <>
          <div className="metrics-grid">
            {items.map((item) => (
              <div key={item.label} className="metric-item">
                <span className="metric-label">{item.label}</span>
                <span className="metric-value">{formatLatency(item.value)}</span>
              </div>
            ))}
          </div>
          {totalMs != null && (
            <div className="ops-row ops-row-total">
              <span className="ops-label">Total</span>
              <span className="ops-value ops-mono">{formatLatency(totalMs)}</span>
            </div>
          )}
        </>
      )}
    </div>
  )
}
