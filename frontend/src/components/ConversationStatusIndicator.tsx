import { useMemo } from 'react'
import { PHASE, type ConversationPhase } from '../protocol/socket-protocol'
import { phaseToDisplayState } from '../adapters/phaseToDisplayState'

interface ConversationStatusIndicatorProps {
  phase: ConversationPhase
  audioLevel: number
}

const AUDIO_BAR_COUNT = 5
const BAR_DECAY = 0.85

function AudioBars({ level }: { level: number }) {
  const heights = useMemo(() => {
    const base = Math.min(1, level * 2)
    return Array.from({ length: AUDIO_BAR_COUNT }, (_, i) => {
      const offset = (i - (AUDIO_BAR_COUNT - 1) / 2) * 0.15
      const h = Math.max(0.15, base * (1 - Math.abs(offset)) * Math.pow(BAR_DECAY, i))
      return h
    })
  }, [level])

  return (
    <div className="status-indicator-audio-bars" role="img" aria-label="Audio level">
      {heights.map((h, i) => (
        <div
          key={i}
          className="status-indicator-bar"
          style={{ '--bar-height': h } as React.CSSProperties}
        />
      ))}
    </div>
  )
}

export function ConversationStatusIndicator({ phase, audioLevel }: ConversationStatusIndicatorProps) {
  const display = useMemo(
    () => phaseToDisplayState(phase, audioLevel),
    [phase, audioLevel],
  )

  return (
    <div
      className={`status-indicator status-indicator-${display.state}`}
      data-state={display.state}
    >
      <div className="status-indicator-content">
        {display.showAudioBars && (
          <AudioBars level={audioLevel} />
        )}
        {!display.showAudioBars && (phase === PHASE.Transcribing || phase === PHASE.Analyzing) && (
          <div className="status-indicator-pulse" aria-hidden />
        )}
        {phase === PHASE.Error && (
          <div className="status-indicator-error-dot" aria-hidden />
        )}
        <span className="status-indicator-label">{display.label}</span>
      </div>
    </div>
  )
}
