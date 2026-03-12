import { Volume2, VolumeX, Loader2, AlertCircle, Database } from 'lucide-react'
import type { TTSStatus } from '../../hooks/useTTS'

export type MemoryStatus = 'empty' | 'available' | 'used'

interface Tier2StatusCardProps {
  ttsStatus: TTSStatus
  ttsEnabled: boolean
  memoryUsedLastTurn: boolean | null
  memoryAvailable: boolean
}

function TTSIcon({ status, enabled }: { status: TTSStatus; enabled: boolean }) {
  if (!enabled) return <VolumeX size={14} className="icon-muted" />
  if (status === 'speaking') return <Loader2 size={14} className="icon-amber step-spin" />
  if (status === 'error') return <AlertCircle size={14} className="icon-red" />
  return <Volume2 size={14} className="icon-green" />
}

function ttsLabel(status: TTSStatus, enabled: boolean): string {
  if (!enabled) return 'Disabled'
  if (status === 'speaking') return 'Speaking'
  if (status === 'error') return 'Error'
  return 'Idle'
}

function ttsBadge(status: TTSStatus, enabled: boolean): string {
  if (!enabled) return 'badge-gray'
  if (status === 'speaking') return 'badge-amber'
  if (status === 'error') return 'badge-red'
  return 'badge-green'
}

function getMemoryStatus(memoryUsedLastTurn: boolean | null, memoryAvailable: boolean): MemoryStatus {
  if (memoryUsedLastTurn === true) return 'used'
  if (memoryAvailable) return 'available'
  return 'empty'
}

function memoryBadgeClass(status: MemoryStatus): string {
  if (status === 'used') return 'badge-amber'
  if (status === 'available') return 'badge-green'
  return 'badge-gray'
}

function memoryLabel(status: MemoryStatus): string {
  if (status === 'used') return 'Used (last turn)'
  if (status === 'available') return 'Available'
  return 'Empty'
}

export function Tier2StatusCard({
  ttsStatus,
  ttsEnabled,
  memoryUsedLastTurn,
  memoryAvailable,
}: Tier2StatusCardProps) {
  const memoryStatus = getMemoryStatus(memoryUsedLastTurn, memoryAvailable)

  return (
    <div className="ops-card">
      <h3 className="ops-card-title">Tier 2 Status</h3>

      <div className="ops-row">
        <TTSIcon status={ttsStatus} enabled={ttsEnabled} />
        <span className="ops-label">TTS</span>
        <span className={`badge ${ttsBadge(ttsStatus, ttsEnabled)}`}>
          {ttsLabel(ttsStatus, ttsEnabled)}
        </span>
      </div>

      <div className="ops-row">
        <Database
          size={14}
          className={
            memoryStatus === 'used'
              ? 'icon-amber'
              : memoryStatus === 'available'
                ? 'icon-green'
                : 'icon-muted'
          }
        />
        <span className="ops-label">Conversation Memory</span>
        <span className={`badge ${memoryBadgeClass(memoryStatus)}`}>
          {memoryLabel(memoryStatus)}
        </span>
      </div>
    </div>
  )
}
