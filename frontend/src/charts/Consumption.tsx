import { useEffect, useRef, useState } from 'react'
import { ChartSpline, Table2 } from 'lucide-react'
import type { Snapshot, Sample } from '../api/contracts'
import { number } from '../shared/format'

function Plot({ series, dark }: { series: Sample[]; dark: boolean }) {
  const element = useRef<HTMLDivElement>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let dispose: (() => void) | undefined
    let cancelled = false
    void import('./plot')
      .then(({ draw }) => {
        if (!cancelled && element.current) dispose = draw(element.current, series, dark)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
      dispose?.()
    }
  }, [series, dark])
  if (failed)
    return <p role="alert">Chart unavailable. Select Table view to inspect the readings.</p>
  return (
    <div
      className="plot"
      ref={element}
      role="img"
      aria-label="Energy in kWh by interval. Use the table view for values."
    />
  )
}

export function Consumption({
  data,
  dark,
  selection,
}: {
  data?: Snapshot
  dark: boolean
  selection: string
}) {
  const [table, setTable] = useState(false)
  return (
    <section className="card consumption">
      <div className="card-head">
        <h2>Energy consumption</h2>
        <div className="switch">
          <button aria-label="Chart view" aria-pressed={!table} onClick={() => setTable(false)}>
            <ChartSpline size={16} />
          </button>
          <button aria-label="Table view" aria-pressed={table} onClick={() => setTable(true)}>
            <Table2 size={16} />
          </button>
        </div>
      </div>
      {!data ? (
        <div className="plot" />
      ) : table ? (
        <div className="values" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Interval</th>
                <th>Current (kWh)</th>
                <th>Previous (kWh)</th>
              </tr>
            </thead>
            <tbody>
              {data.series.map((s) => (
                <tr key={s.label}>
                  <td>{s.label}</td>
                  <td>{number(s.current, 2)}</td>
                  <td>{number(s.previous, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <div className="legend">
            <span />
            Current period
            <span />
            Previous period<b>kWh</b>
          </div>
          <Plot key={selection} series={data.series} dark={dark} />
        </>
      )}
    </section>
  )
}
