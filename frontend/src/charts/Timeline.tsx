import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { ChartLine, Table2 } from 'lucide-react'
import type { Building, Period, Snapshot } from '../api/contracts'
import { finding, intervals, type Interval } from '../dashboard/analysis'
import { number, signed } from '../shared/format'
import { NotLoaded, Switch } from '../shared/ui'
import type { Drawing, Lane } from './plot'

function Plot({
  rows,
  lanes,
  dark,
  brief,
  marked,
  describedBy,
}: {
  rows: Interval[]
  lanes: Lane[]
  dark: boolean
  brief: boolean
  marked?: number
  describedBy: string
}) {
  const element = useRef<HTMLDivElement>(null)
  const [drawing, setDrawing] = useState<Drawing>()
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let current: Drawing | undefined
    let cancelled = false
    void import('./plot')
      .then(({ draw }) => {
        if (cancelled || !element.current) return
        // Colors are read from the active theme's tokens, so a theme change redraws.
        element.current.dataset.palette = dark ? 'dark' : 'light'
        current = draw(element.current, rows, lanes, brief)
        setDrawing(current)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
      setDrawing(undefined)
      current?.dispose()
    }
  }, [rows, lanes, dark, brief])
  useEffect(() => drawing?.mark(marked), [drawing, marked])
  if (failed)
    return (
      <p role="alert" className="plot-failed">
        Chart unavailable. Select Table to inspect the readings.
      </p>
    )
  return (
    <div
      className="plot"
      ref={element}
      role="img"
      aria-label={
        (brief ? 'Energy' : 'Energy, difference from the previous period,') +
        ' and alerts by interval. Select Table for the values.'
      }
      aria-describedby={describedBy}
    />
  )
}

interface Props {
  data?: Snapshot
  period: Period
  buildings: Building[]
  plates: Record<string, string>
  dark: boolean
  /** Changes with campus, building or period, so a drawing never outlives its selection. */
  selection: string
  /** Alert whose interval stays highlighted while it is open in the queue. */
  opened?: string
  /** Energy and alerts only, for docking under the campus drawing. */
  brief?: boolean
  children?: ReactNode
}
const views = [
  { id: 'chart', name: 'Chart', label: 'Chart view', icon: ChartLine },
  { id: 'table', name: 'Table', label: 'Table view', icon: Table2 },
] as const

export function Timeline({
  data,
  period,
  buildings,
  plates,
  dark,
  selection,
  opened,
  brief = false,
  children,
}: Props) {
  const [view, setView] = useState<'chart' | 'table'>('chart')
  const summary = useId()
  const rows = useMemo(() => (data ? intervals(data, period) : []), [data, period])
  const lanes = useMemo(
    () =>
      buildings
        .filter((b) => data?.usage.some((u) => u.id === b.id))
        .map((b) => ({ ...b, code: plates[b.id] })),
    [buildings, data, plates],
  )
  const marked = rows.findIndex((row) => row.alerts.some((alert) => alert.id === opened))
  return (
    <section className="timeline">
      <header>
        <div>
          <h2>{period === '24h' ? 'Energy by hour' : 'Energy by day'}</h2>
          <p id={summary}>{rows.length > 0 && finding(rows, period)}</p>
        </div>
        <div className="timeline-tools">
          <Switch label="View" value={view} options={[...views]} onChange={setView} />
          {children}
        </div>
      </header>
      {!data ? (
        <div className="plot">
          <NotLoaded what="Readings" />
        </div>
      ) : view === 'table' ? (
        <div className="values" tabIndex={0} role="region" aria-label="Readings by interval">
          <table>
            <thead>
              <tr>
                <th>Interval</th>
                <th>Current (kWh)</th>
                <th>Previous (kWh)</th>
                <th>Difference (kWh)</th>
                <th>Alerts</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.label}>
                  <td>{row.label}</td>
                  <td>{number(row.current, 2)}</td>
                  <td>{number(row.previous, 2)}</td>
                  <td>{signed(row.difference, 2)}</td>
                  <td>
                    {row.alerts.map((a) => plates[a.building] + ' ' + a.title).join(', ') || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <div className="legend" aria-hidden>
            <i className="now" />
            Current
            <i className="before" />
            Previous
          </div>
          <Plot
            key={selection}
            {...{ rows, lanes, dark, brief }}
            marked={marked < 0 ? undefined : marked}
            describedBy={summary}
          />
        </>
      )}
    </section>
  )
}
