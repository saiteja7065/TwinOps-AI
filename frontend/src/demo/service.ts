import { alerts, campuses } from './fixtures'
import type { EnergyService, Scope, Snapshot, Summary } from '../api/contracts'

const profile = [
  102, 92, 98, 84, 88, 107, 136, 185, 248, 266, 251, 285, 310, 276, 252, 298, 334, 316, 278, 214,
  188, 164, 151, 143,
]
const previous = [
  95, 102, 92, 98, 91, 115, 128, 164, 194, 219, 212, 260, 239, 214, 227, 259, 270, 246, 215, 206,
  156, 143, 139, 131,
]
const sizes: Record<string, number> = {
  a: 0.39,
  b: 0.28,
  c: 0.21,
  d: 0.12,
  e: 0.31,
  f: 0.22,
  g: 0.17,
  h: 0.09,
}
const priorAnomalies: Record<string, number> = { a: 3, b: 1, c: 1, d: 0, e: 2, f: 0, g: 1, h: 0 }
const tariff = 8.5
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0)
const end = Date.UTC(2026, 11, 16)
const date = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })

// Each series ends at the same synthetic snapshot. Daily totals integrate 24
// hourly average loads, so changing the window does not change current demand.
function hourly(id: string, ago: number) {
  const factor = ago < 2 ? 1 : 0.93 + 0.13 * Math.cos(ago * 2.4) - (ago % 7 === 3 ? 0.18 : 0)
  return (ago === 1 ? previous : profile).map(
    (v, i) => v * sizes[id] * factor * (1 + 0.08 * Math.sin(id.charCodeAt(0) * 3 + i * 0.7 + ago)),
  )
}

export function overview({ campus, building, period }: Scope): Snapshot {
  const site = campuses.find((c) => c.id === campus)
  if (!site) throw new Error('Campus unavailable')
  const buildings = site.buildings.filter((b) => building === 'all' || b.id === building)
  const days = period === '24h' ? 1 : period === '7d' ? 7 : 30
  const recent = alerts.filter(
    (a) => buildings.some((b) => b.id === a.building) && a.ageHours < days * 24,
  )
  const data = buildings.map((b) => ({
    ...b,
    days: Array.from({ length: days * 2 }, (_, i) => hourly(b.id, i)),
  }))
  const usage = data.map((b) => ({
    id: b.id,
    name: b.name,
    kWh: sum(b.days.slice(0, days).map(sum)),
    attention: recent.some((a) => a.active && a.building === b.id),
  }))
  const energy = (offset: number, hour?: number) =>
    sum(data.map((b) => (hour === undefined ? sum(b.days[offset]) : b.days[offset][hour])))
  const series = Array.from({ length: days === 1 ? 24 : days }, (_, i) => {
    if (days === 1)
      return {
        label: String(i).padStart(2, '0') + ':00',
        current: energy(0, i),
        previous: energy(1, i),
      }
    const offset = days - 1 - i
    return {
      label: date.format(end - offset * 86400000),
      current: energy(offset),
      previous: energy(offset + days),
    }
  })
  function summarize(key: 'current' | 'previous'): Summary {
    const kWh = sum(series.map((s) => s[key]))
    return {
      kWh,
      cost: kWh * tariff,
      kW: energy(key === 'current' ? 0 : days, 23),
      anomalies:
        key === 'current'
          ? recent.filter((a) => a.active).length
          : sum(buildings.map((b) => priorAnomalies[b.id])),
    }
  }
  return {
    source: 'synthetic',
    asOf: '16 Dec 2026 · 23:59 IST',
    current: summarize('current'),
    previous: summarize('previous'),
    series,
    usage,
    alerts: recent,
  }
}

export const demoService: EnergyService = {
  campuses: async () => campuses,
  overview: async (scope) => overview(scope),
}
