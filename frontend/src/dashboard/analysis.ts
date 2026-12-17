import type { Alert, Period, Sample, Snapshot } from '../api/contracts'
import { number, priorRanges } from '../shared/format'

// Everything here is arithmetic on fields the service already returned. Nothing
// is estimated, forecast or inferred.

const severity = { High: 0, Medium: 1, Low: 2 }

/** Open alerts first, then by severity, then the most recent. */
export const byPriority = (a: Alert, b: Alert) =>
  Number(b.active) - Number(a.active) ||
  severity[a.severity] - severity[b.severity] ||
  a.ageHours - b.ageHours

export interface Interval extends Sample {
  difference: number
  alerts: Alert[]
}

/**
 * Join alerts to the interval they were raised in, counting back from the snapshot.
 * Samples carry no timestamp, so if one is missing the count can land on a neighbour.
 * An alert that cannot be placed stays in the alert list and off the time axis.
 */
export function intervals(data: Snapshot, period: Period): Interval[] {
  const hours = period === '24h' ? 1 : 24
  const rows: Interval[] = data.series.map((s) => ({
    ...s,
    difference: s.current - s.previous,
    alerts: [],
  }))
  // Every period is named after its number of intervals: 24 hours, 7 days or 30 days.
  if (rows.length !== parseInt(period)) return rows
  for (const alert of [...data.alerts].sort(byPriority))
    if (Number.isFinite(alert.ageHours))
      rows[rows.length - 1 - Math.floor(alert.ageHours / hours)]?.alerts.push(alert)
  return rows
}

/** What a chart reports about a mark under the pointer. */
export interface Mark {
  value?: unknown
}

/**
 * The interval shared by the marks under the pointer. Every series stores an interval's
 * place on the time axis as its first value, and that place is what resolves it. A mark's
 * index within its own series is not a time: the alert series skips quiet intervals.
 * Marks that name no interval, or disagree, resolve to nothing instead of to a neighbour.
 */
export function intervalOf(marks: Mark[], rows: Interval[]): Interval | undefined {
  const places: unknown[] = marks.map(({ value }) => (Array.isArray(value) ? value[0] : undefined))
  const [place] = places
  return typeof place === 'number' && places.every((other) => other === place)
    ? rows[place]
    : undefined
}

export function peakIndex(rows: Sample[]) {
  return rows.reduce((best, row, i) => (row.current > rows[best].current ? i : best), 0)
}

/** One sentence that says how this period compares and where the gap is widest. */
export function finding(rows: Interval[], period: Period) {
  const above = rows.filter((row) => row.difference > 0)
  const prior = priorRanges[period]
  if (!above.length) return 'At or below the ' + prior + ' throughout.'
  const widest = above.reduce((best, row) => (row.difference > best.difference ? row : best))
  return (
    `Above the ${prior} in ${above.length} of ${rows.length} ` +
    `${period === '24h' ? 'hours' : 'days'}. ` +
    `Widest gap at ${widest.label}, ${number(widest.difference)} kWh higher.`
  )
}

export interface Health {
  kWh: number
  open: Alert[]
  worst?: Alert['severity']
}

/** Campus health by building, read from the campus-wide snapshot. */
export function health(campus?: Snapshot): Map<string, Health> {
  return new Map(
    campus?.usage.map(({ id, kWh }) => {
      const open = campus.alerts.filter((a) => a.active && a.building === id).sort(byPriority)
      return [id, { kWh, open, worst: open[0]?.severity }]
    }),
  )
}
