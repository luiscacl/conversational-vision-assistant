import { HeartPulse } from 'lucide-react'
import type { HealthCheckResult } from '../../types'
import { getHealthBadgeClass } from '../../adapters/dashboardSelectors'

const FRIENDLY_NAMES: Record<string, string> = {
  api: 'API',
  session_manager: 'Session Manager',
  transcription_provider: 'OpenAI Transcription',
  vision_provider: 'OpenAI Vision',
}

interface HealthStatusPanelProps {
  healthData: HealthCheckResult | null
  lastCheckedAt: string | null
}

export function HealthStatusPanel({ healthData, lastCheckedAt }: HealthStatusPanelProps) {
  if (!healthData) {
    return (
      <div className="ops-card">
        <h3 className="ops-card-title">
          <HeartPulse size={14} /> System Health
        </h3>
        <div className="ops-empty">Waiting for health check...</div>
      </div>
    )
  }

  const entries = Object.entries(healthData.components)
  const overallStatus = healthData.status ?? 'unknown'

  return (
    <div className="ops-card">
      <h3 className="ops-card-title">
        <HeartPulse size={14} /> System Health
      </h3>

      <div className="ops-row ops-row-summary">
        <span className="ops-label">Overall</span>
        <span className={`badge ${getHealthBadgeClass(overallStatus)}`}>{overallStatus}</span>
      </div>

      {entries.length === 0 ? (
        <div className="ops-empty">No component data</div>
      ) : (
        entries.map(([key, comp]) => (
          <div key={key} className="ops-row">
            <span className="ops-label">{FRIENDLY_NAMES[key] ?? key}</span>
            <span className={`badge ${getHealthBadgeClass(comp.status)}`}>{comp.status}</span>
            {comp.latencyMs != null && (
              <span className="ops-latency">{comp.latencyMs.toFixed(0)} ms</span>
            )}
          </div>
        ))
      )}

      {lastCheckedAt && (
        <div className="ops-footer">
          Checked {new Date(lastCheckedAt).toLocaleTimeString()}
        </div>
      )}
    </div>
  )
}
