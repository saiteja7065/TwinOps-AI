import { ChevronDown } from 'lucide-react'
import type { Building, Snapshot } from '../api/contracts'
import { age, raisedAt } from '../shared/format'
import { Plate, Priority } from '../shared/ui'
import { byPriority } from './analysis'

interface Props {
  data: Snapshot
  buildings: Building[]
  plates: Record<string, string>
  /** Read state applies to the notification list only. */
  read?: string[]
  onRead?: (id: string) => void
  /** Set together when a timeline follows the open alert, so the two never disagree. */
  opened?: string
  onOpen?: (id?: string) => void
  /** Offer a shortcut from an alert to its building. */
  inspect?: (building: string) => void
}

/** Open alerts first, most severe first. Priority is shape, word and color together. */
export function Alerts({ data, buildings, plates, read, onRead, opened, onOpen, inspect }: Props) {
  if (!data.alerts.length) return <p className="empty">No alerts in this time range.</p>
  return (
    <div className="alert-list">
      {[...data.alerts].sort(byPriority).map((item) => {
        const unread = read && !read.includes(item.id)
        const building = buildings.find((b) => b.id === item.building)?.name
        return (
          <details
            key={item.id}
            open={onOpen && item.id === opened}
            className={(item.active ? '' : 'resolved') + (unread ? ' unread' : '')}
            onToggle={(event) => {
              const { open } = event.currentTarget
              if (open && unread) onRead?.(item.id)
              if (open) onOpen?.(item.id)
              else if (item.id === opened) onOpen?.()
            }}
          >
            <summary>
              <Priority level={item.severity} open={item.active} />
              <span className="alert-title">
                {item.title}
                {unread && <i className="unread-mark" role="img" aria-label="Unread" />}
              </span>
              <span className="alert-level">{item.active ? item.severity : 'Resolved'}</span>
              <ChevronDown size={14} aria-hidden />
              <span className="alert-place">
                <Plate>{plates[item.building]}</Plate>
                <span>
                  {building},{' '}
                  <time title={age(item.ageHours)}>{raisedAt(data.asOf, item.ageHours)}</time>
                </span>
              </span>
            </summary>
            <div className="alert-detail">
              <p>{item.detail}</p>
              {inspect && (
                <button className="text-btn" onClick={() => inspect(item.building)}>
                  Show only {building}
                </button>
              )}
            </div>
          </details>
        )
      })}
    </div>
  )
}
