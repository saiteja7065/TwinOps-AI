import { useRef, type ReactNode } from 'react'
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  ArrowRight,
  CalendarDays,
  Download,
  IndianRupee,
  TriangleAlert,
  Zap,
} from 'lucide-react'
import type { Building, Period, Scope, Snapshot } from '../api/contracts'
import { exportCsv, ranges, number } from '../shared/format'
import { Select } from '../shared/ui'
import { Campus } from './Campus'
import { Alerts } from './Alerts'
import { Consumption } from '../charts/Consumption'

interface Props {
  data?: Snapshot
  pending: boolean
  updating: boolean
  failed: boolean
  retry: () => void
  scope: Scope
  campus: string
  building: string
  buildings: Building[]
  dark: boolean
  synthetic: ReactNode
  selectBuilding: (id: string) => void
  changePeriod: (p: Period) => void
  showAlerts: () => void
}
const periods = (Object.keys(ranges) as Period[]).map((id) => ({ id, name: ranges[id] }))
const cards = [
  { key: 'kWh', title: 'Total consumption', icon: Zap },
  { key: 'kW', title: 'Current demand', icon: Activity },
  { key: 'cost', title: 'Estimated cost', icon: IndianRupee },
  { key: 'anomalies', title: 'Active anomalies', icon: TriangleAlert },
] as const

function Metrics({ data, period }: { data?: Snapshot; period: Period }) {
  return (
    <div className="metrics">
      {cards.map(({ key, title, icon: Icon }) => {
        if (!data)
          return (
            <article className="card metric min-h-36" key={key}>
              <h2>
                <span className="tile">
                  <Icon size={18} />
                </span>
                {title}
              </h2>
              <strong>—</strong>
            </article>
          )
        const value = data.current[key],
          prior = data.previous[key],
          delta = value - prior
        const Arrow = delta > 0 ? ArrowUpRight : ArrowDownRight
        const unit = key === 'kWh' || key === 'kW' ? key : ''
        const change =
          key === 'anomalies' || !prior
            ? number(Math.abs(delta))
            : number((100 * Math.abs(delta)) / prior, 1) + '%'
        return (
          <article className={'card metric ' + key} key={key}>
            <h2>
              <span className="tile">
                <Icon size={18} />
              </span>
              {title}
            </h2>
            <strong>
              {key === 'cost' ? '₹' : ''}
              {number(value, key === 'kW' ? 1 : 0)} <span>{unit}</span>
            </strong>
            <div className="trend">
              {delta === 0 ? (
                'Unchanged'
              ) : (
                <b className={delta > 0 ? 'up' : 'down'}>
                  <Arrow size={15} />
                  <span className="sr-only">{delta > 0 ? 'Up' : 'Down'}</span>
                  {change}
                </b>
              )}
              {' vs previous ' + period}
            </div>
          </article>
        )
      })}
    </div>
  )
}

export function Dashboard({
  data,
  pending,
  updating,
  failed,
  retry,
  scope,
  campus,
  building,
  buildings,
  dark,
  synthetic,
  selectBuilding,
  changePeriod,
  showAlerts,
}: Props) {
  const all = scope.building === 'all'
  const selectedRow = useRef<HTMLButtonElement>(null)
  // Keep the selected row and map controls focusable while its measurements load.
  const readings = data && [...data.usage].sort((a, b) => b.kWh - a.kWh)
  const ranked = readings ?? buildings.filter((b) => all || b.id === scope.building)
  const canExport = !!data && !pending && !updating && !failed
  return (
    <>
      <div className="heading">
        <div className="page-title">
          <h1>Energy overview</h1>
          {synthetic}
          <span role="status" className="text-sm text-[var(--muted)] empty:sr-only">
            {pending
              ? 'Loading selected readings…'
              : updating
                ? 'Updating readings…'
                : !data && !failed
                  ? 'No buildings available for this selection.'
                  : ''}
          </span>
        </div>
        <div className="actions">
          <Select
            label="Time range"
            icon={CalendarDays}
            options={periods}
            value={scope.period}
            onSelect={changePeriod}
          />
          <button
            className="primary aria-disabled:opacity-50"
            aria-disabled={!canExport}
            onClick={() => {
              if (canExport) exportCsv(data, campus, building, scope.period)
            }}
          >
            <Download size={16} />
            Export CSV
          </button>
        </div>
      </div>
      {failed && (
        <div role="alert" className="mb-3 flex items-center gap-3">
          {data
            ? 'Refresh failed. Showing the last successful readings for this selection.'
            : 'Unable to load the selected readings.'}
          <button className="text-btn" disabled={updating} onClick={retry}>
            Try again
          </button>
        </div>
      )}
      <Metrics data={data} period={scope.period} />
      <div className="panels">
        <Consumption data={data} dark={dark} selection={JSON.stringify(scope)} />
        <Campus buildings={buildings} active={scope.building} select={selectBuilding} data={data} />
        <section className="card breakdown">
          <div className="card-head">
            <h2>Consumption by building</h2>
            {all ? (
              <span>kWh</span>
            ) : (
              <button
                className="text-btn"
                onClick={() => {
                  selectedRow.current?.focus()
                  selectBuilding('all')
                }}
              >
                Show all
              </button>
            )}
          </div>
          {ranked.map((b, index) => {
            const usage = readings?.[index]
            return (
              <button
                key={b.id}
                ref={all ? undefined : selectedRow}
                className="rank"
                onClick={() => selectBuilding(all ? b.id : 'all')}
              >
                <span>
                    <span className="sr-only">{all ? 'Filter by ' : 'Clear filter for '}</span>
                  {usage && (
                    <i
                      className={'dot ' + (usage.attention ? 'attention' : '')}
                      aria-label={usage.attention ? 'Needs attention' : 'Operational'}
                    />
                  )}
                  {b.name}
                </span>
                {usage && (
                  <>
                    <span className="track">
                      <i style={{ width: (usage.kWh / (readings?.[0].kWh || 1)) * 100 + '%' }} />
                    </span>
                    <b>
                      {number(usage.kWh)}
                      {!all && ' kWh'}
                    </b>
                  </>
                )}
              </button>
            )
          })}
        </section>
        <section className="card recent">
          <div className="card-head">
            <h2>Recent alerts</h2>
            <button className="text-btn" onClick={showAlerts}>
              View all <ArrowRight size={15} />
            </button>
          </div>
          {data && <Alerts data={data} />}
        </section>
      </div>
      {data && <footer>Synthetic snapshot · {data.asOf} · ₹8.50/kWh</footer>}
    </>
  )
}
