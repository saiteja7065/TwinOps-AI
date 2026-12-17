import { CircleAlert, TriangleAlert, CircleCheck, ChevronDown } from 'lucide-react'
import type { Snapshot } from '../api/contracts'
import { age } from '../shared/format'

const icons = { High: CircleAlert, Medium: TriangleAlert, Low: CircleCheck }
export function Alerts({
  data,
  read,
  onRead,
}: {
  data: Snapshot
  read?: string[]
  onRead?: (id: string) => void
}) {
  if (!data.alerts.length) return <p className="empty">No alerts in this time range.</p>
  return (
    <div className="alert-list">
      {data.alerts.slice(0, read ? undefined : 3).map((item) => {
        const Icon = icons[item.severity]
        return (
          <details
            key={item.id}
            onToggle={(event) => {
              if (event.currentTarget.open && !read?.includes(item.id)) onRead?.(item.id)
            }}
          >
            <summary>
              <span className={'tile ' + item.severity}>
                <Icon size={17} />
              </span>
              <span>
                {item.title}
                <small>{data.usage.find((b) => b.id === item.building)?.name}</small>
              </span>
              {read && !read.includes(item.id) && <i className="dot" aria-label="Unread" />}
              <time>{age(item.ageHours)}</time>
              <ChevronDown size={14} />
            </summary>
            <p>
              {item.active ? item.severity + ' priority' : 'Resolved'} · {item.detail}
            </p>
          </details>
        )
      })}
    </div>
  )
}
