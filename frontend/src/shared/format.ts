import type { Period, Snapshot } from '../api/contracts'
export const ranges: Record<Period, string> = {
  '24h': 'Last 24 hours',
  '7d': 'Last 7 days',
  '30d': 'Last 30 days',
}
export const number = (value: number, digits = 0) =>
  value.toLocaleString('en-IN', { maximumFractionDigits: digits })
export function age(hours: number) {
  if (hours < 1) return Math.round(hours * 60) + ' min ago'
  if (hours < 24) return hours + 'h ago'
  return Math.floor(hours / 24) + 'd ago'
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
