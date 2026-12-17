import { useRef, type CSSProperties } from 'react'
import type { Building } from '../api/contracts'
import { number, share } from '../shared/format'
import { Plate, Priority } from '../shared/ui'
import type { Health } from './analysis'

interface Props {
  buildings: Building[]
  plates: Record<string, string>
  active: string
  select: (id: string) => void
  health: Map<string, Health>
}

/**
 * The campus total drawn as a busbar, tapped by one feeder per building. Each feeder is
 * as wide as its share, so the page's main comparison is also its building selector.
 */
export function LoadBus({ buildings, plates, active, select, health }: Props) {
  const selectedRow = useRef<HTMLButtonElement>(null)
  const load = (id: string) => health.get(id)?.kWh ?? 0
  const total = buildings.reduce((sum, b) => sum + load(b.id), 0)
  // Without readings the bar is hollow: equal widths then mean nothing but selection.
  const ranked = total ? [...buildings].sort((a, b) => load(b.id) - load(a.id)) : buildings
  // A feeder narrower than its own label cannot be read, so list those campuses instead.
  const long = buildings.length > 6 || ranked.some((b) => total && load(b.id) / total < 0.08)
  return (
    <section
      tabIndex={-1}
      data-refresh="comparison"
      aria-label="Consumption by building"
      className={'bus' + (long ? ' long' : '') + (total ? '' : ' idle')}
    >
      <header>
        <h2>Consumption by building</h2>
        {active !== 'all' && (
          <button
            className="text-btn"
            onClick={() => {
              selectedRow.current?.focus()
              select('all')
            }}
          >
            Show all
          </button>
        )}
      </header>
      <div className="feeders">
        {ranked.map((b) => {
          const item = health.get(b.id)
          const on = b.id === active
          return (
            <button
              key={b.id}
              id={'feeder-' + b.id}
              ref={on ? selectedRow : undefined}
              className={'rank feeder' + (on ? ' selected' : active === 'all' ? '' : ' quiet')}
              aria-pressed={on}
              style={
                {
                  '--load': total ? load(b.id) : 1,
                  '--of-largest': total ? load(b.id) / load(ranked[0].id) : 0,
                } as CSSProperties
              }
              onClick={() => select(on ? 'all' : b.id)}
            >
              <span className="conductor" aria-hidden />
              <span className="feeder-name">
                <Plate>{plates[b.id]}</Plate>
                <span className="sr-only">{on ? 'Clear filter for ' : 'Filter by '}</span>
                <span title={b.name}>{b.name}</span>
              </span>
              <span className="feeder-load">
                {item && (
                  <>
                    <b>{number(item.kWh)}</b> kWh <span>{total > 0 && share(item.kWh, total)}</span>
                  </>
                )}
              </span>
              <span className="feeder-state">
                {item &&
                  (item.worst ? (
                    <>
                      <Priority level={item.worst} />
                      {item.open.length} open
                    </>
                  ) : (
                    'No open alerts'
                  ))}
              </span>
            </button>
          )
        })}
      </div>
    </section>
  )
}
