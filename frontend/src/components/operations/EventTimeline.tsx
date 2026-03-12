import { useState } from 'react'
import { ChevronDown, ChevronRight } from 'lucide-react'
import type { TimelineEvent } from '../../types'

interface EventTimelineProps {
  events: TimelineEvent[]
}

function levelDotClass(level: TimelineEvent['level']): string {
  if (level === 'success') return 'dot-green'
  if (level === 'error') return 'dot-red'
  if (level === 'warning') return 'dot-amber'
  return 'dot-blue'
}

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString(undefined, {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return iso
  }
}

export function EventTimeline({ events }: EventTimelineProps) {
  const [expanded, setExpanded] = useState(false)
  const reversed = [...events].reverse()

  return (
    <div className="ops-card">
      <button
        className="ops-card-title ops-collapsible-header"
        onClick={() => setExpanded((v) => !v)}
        type="button"
      >
        {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        Event Timeline
        <span className="badge badge-sm badge-gray">{events.length}</span>
      </button>

      {expanded && (
        <div className="timeline-list">
          {reversed.length === 0 ? (
            <div className="ops-empty">No events recorded</div>
          ) : (
            reversed.map((evt) => (
              <div key={evt.id} className="timeline-row">
                <span className={`timeline-dot ${levelDotClass(evt.level)}`} />
                <span className="timeline-time">{formatTime(evt.timestamp)}</span>
                <span className="timeline-event">{evt.event}</span>
                {evt.detail && <span className="timeline-detail">{evt.detail}</span>}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}
