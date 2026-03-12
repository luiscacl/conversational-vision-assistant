import { Volume2, VolumeX, Loader2, AlertCircle } from 'lucide-react'
import type { TTSStatus } from '../hooks/useTTS'

interface TTSIndicatorProps {
  status: TTSStatus
  enabled: boolean
  onToggle: () => void
  disabled?: boolean
}

const LABELS: Record<TTSStatus, string> = {
  disabled: 'TTS off',
  idle: 'TTS on',
  speaking: 'Speaking…',
  error: 'TTS error',
}

export function TTSIndicator({ status, enabled, onToggle, disabled }: TTSIndicatorProps) {
  const title = LABELS[status]

  return (
    <button
      type="button"
      className="tts-indicator"
      onClick={onToggle}
      disabled={disabled}
      title={title}
      aria-label={title}
    >
      {status === 'speaking' && (
        <Loader2 size={16} className="tts-indicator-icon tts-indicator-pulse" aria-hidden />
      )}
      {status === 'error' && (
        <AlertCircle size={16} className="tts-indicator-icon tts-indicator-error" aria-hidden />
      )}
      {status !== 'speaking' && status !== 'error' && (
        enabled
          ? <Volume2 size={16} className="tts-indicator-icon" aria-hidden />
          : <VolumeX size={16} className="tts-indicator-icon tts-indicator-muted" aria-hidden />
      )}
    </button>
  )
}
