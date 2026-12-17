import type { Period, Snapshot } from '../api/contracts'
import { number, priorRanges, signed } from '../shared/format'
import { Priority } from '../shared/ui'
import { Zap, Activity, IndianRupee, TriangleAlert } from 'lucide-react'

const measures = [
  { key: 'kWh', title: 'Total consumption', unit: 'kWh', digits: 0, icon: Zap },
  { key: 'kW', title: 'Current demand', unit: 'kW', digits: 1, icon: Activity },
  { key: 'cost', title: 'Estimated cost', unit: '', digits: 0, icon: IndianRupee },
] as const
const amount = (key: string, value: number, digits: number) =>
  (key === 'cost' ? '₹' : '') + number(value, digits)

/** Change is stated in ink, never in alarm colors: higher use is information, not a fault. */
function Change({ value, prior, was }: { value: number; prior: number; was: string }) {
  const delta = value - prior
  if (!delta) return <>Unchanged from {was}</>
  return (
    <>
      <b>{prior ? signed((100 * delta) / prior, 1) + '%' : signed(delta)}</b> from {was}
    </>
  )
}

export function Readouts({ data, period }: { data?: Snapshot; period: Period }) {
  const open = data?.alerts.filter((a) => a.active) ?? []
  const levels = (['High', 'Medium', 'Low'] as const)
    .map((level) => ({ level, count: open.filter((a) => a.severity === level).length }))
    .filter(({ count }) => count)
  return (
    <div
      className="readouts"
      tabIndex={-1}
      role="region"
      aria-label="Energy summary"
      data-refresh="selection"
    >
      {measures.map(({ key, title, unit, digits, icon: Icon }) => (
        <article className={'metric ' + key} key={key}>
          <h2>
            <Icon size={16} aria-hidden />
            {title}
          </h2>
          <strong>
            {data ? amount(key, data.current[key], digits) : '—'}
            {data && unit && (
              <>
                {' '}
                <span>{unit}</span>
              </>
            )}
          </strong>
          <p>
            {data && (
              <>
                <Change
                  value={data.current[key]}
                  prior={data.previous[key]}
                  was={amount(key, data.previous[key], digits)}
                />
                {key === 'kWh' && ' in the ' + priorRanges[period]}
                {key === 'cost' && ', at ₹8.50/kWh'}
              </>
            )}
          </p>
        </article>
      ))}
      <article className="metric anomalies">
        <h2>
          <TriangleAlert size={16} aria-hidden />
          Active anomalies
        </h2>
        <strong>{data ? number(data.current.anomalies) : '—'}</strong>
        <p>
          {levels.map(({ level, count }) => (
            <span key={level} className="level">
              <Priority level={level} />
              {count} {level.toLowerCase()}
            </span>
          ))}
          {data && <span>{number(data.previous.anomalies)} previously</span>}
        </p>
      </article>
    </div>
  )
}
