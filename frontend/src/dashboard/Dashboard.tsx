import type { ReactNode } from 'react'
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
  data: Snapshot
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

function Metrics({ data, period }: { data: Snapshot; period: Period }) {
  return (
    <div className="metrics">
      {cards.map(({ key, title, icon: Icon }) => {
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
  const ranked = [...data.usage].sort((a, b) => b.kWh - a.kWh)
  const all = scope.building === 'all'
  return (
    <>
      <div className="heading">
        <div className="page-title">
          <h1>Energy overview</h1>
          {synthetic}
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
            className="primary"
            onClick={() => exportCsv(data, campus, building, scope.period)}
          >
            <Download size={16} />
            Export CSV
          </button>
        </div>
      </div>
      <Metrics data={data} period={scope.period} />
      <div className="panels">
        <Consumption data={data} dark={dark} />
        <Campus buildings={buildings} active={scope.building} select={selectBuilding} data={data} />
        <section className="card breakdown">
          <div className="card-head">
            <h2>Consumption by building</h2>
            {all ? (
              <span>kWh</span>
            ) : (
              <button className="text-btn" onClick={() => selectBuilding('all')}>
                Show all
              </button>
            )}
          </div>
          {ranked.map((b) => (
            <button key={b.id} className="rank" onClick={() => selectBuilding(all ? b.id : 'all')}>
              <span>
                <i
                  className={'dot ' + (b.attention ? 'attention' : '')}
                  aria-label={b.attention ? 'Needs attention' : 'Operational'}
                />
                {b.name}
              </span>
              <span className="track">
                <i style={{ width: (b.kWh / (ranked[0].kWh || 1)) * 100 + '%' }} />
              </span>
              <b>
                {number(b.kWh)}
                {!all && ' kWh'}
              </b>
            </button>
          ))}
        </section>
        <section className="card recent">
          <div className="card-head">
            <h2>Recent alerts</h2>
            <button className="text-btn" onClick={showAlerts}>
              View all <ArrowRight size={15} />
            </button>
          </div>
          <Alerts data={data} />
        </section>
      </div>
      <footer>Synthetic snapshot · {data.asOf} · ₹8.50/kWh</footer>
    </>
  )
}
