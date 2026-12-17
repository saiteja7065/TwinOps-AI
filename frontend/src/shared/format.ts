import type { Building, Period, Snapshot } from '../api/contracts'
export const ranges: Record<Period, string> = {
  '24h': 'Last 24 hours',
  '7d': 'Last 7 days',
  '30d': 'Last 30 days',
}
export const priorRanges: Record<Period, string> = {
  '24h': 'previous 24 hours',
  '7d': 'previous 7 days',
  '30d': 'previous 30 days',
}
/** Decimals are fixed, so columns line up and 52.0 is not mistaken for a rounder 52. */
export const number = (value: number, digits = 0) =>
  value.toLocaleString('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
export const signed = (value: number, digits = 0) =>
  (Number(value.toFixed(digits)) ? (value > 0 ? '+' : '−') : '') + number(Math.abs(value), digits)
export const share = (part: number, whole: number) =>
  whole ? number((100 * part) / whole) + '%' : '—'

/** Alert ages count back from the synthetic snapshot, not from the viewer's clock. */
export function age(hours: number) {
  const elapsed =
    hours < 1
      ? Math.round(hours * 60) + ' min'
      : hours < 24
        ? hours + ' h'
        : Math.floor(hours / 24) + (hours < 48 ? ' day' : ' days')
  return elapsed + ' before snapshot'
}

/**
 * Clock time an alert was raised, so it can be matched to the timeline axis. The
 * contract carries the snapshot time as text; any other wording falls back to age.
 */
export function raisedAt(asOf: string, hours: number) {
  if (!Number.isFinite(hours)) return 'time unknown'
  const [, day, time] = /^(\d{1,2} \w{3} \d{4}) · (\d{2}:\d{2}) \w+$/.exec(asOf) ?? []
  const end = Date.parse(`${day} ${time} UTC`)
  if (Number.isNaN(end)) return age(hours)
  const [, date, month, , clock] = new Date(end - hours * 3600000).toUTCString().split(' ')
  const short = `${Number(date)} ${month}`
  return (day.startsWith(short + ' ') ? '' : short + ', ') + clock.slice(0, 5)
}

/**
 * Short codes that tie a building together across the bus, timeline, drawing and
 * alerts: initials, or two letters of a one-word name. Clashes are numbered.
 */
export function plateCodes(buildings: Building[]): Record<string, string> {
  const base = buildings.map(({ name }) => {
    const [first = '', second] = name.trim().split(/\s+/)
    return (second ? first[0] + second[0] : first.slice(0, 2)).toUpperCase()
  })
  return Object.fromEntries(
    buildings.map(({ id }, i) => {
      const clash = base.filter((code) => code === base[i]).length > 1
      const nth = base.slice(0, i + 1).filter((code) => code === base[i]).length
      return [id, base[i] + (clash ? nth : '')]
    }),
  )
}

export function exportCsv(data: Snapshot, site: string, building: string, period: Period) {
  const rows = [
    [
      'Source',
      'Campus',
      'Building',
      'Snapshot',
      'Window',
      'Interval',
      'Energy (kWh)',
      'Previous period (kWh)',
    ],
    ...data.series.map((s) => [
      data.source,
      site,
      building,
      data.asOf,
      ranges[period],
      s.label,
      s.current.toFixed(2),
      s.previous.toFixed(2),
    ]),
  ]
  const csv = rows
    .map((row) => row.map((v) => '"' + v.replaceAll('"', '""') + '"').join(','))
    .join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'twinops-synthetic-' + period + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
