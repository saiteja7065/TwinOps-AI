export interface Building {
  id: string
  name: string
}
export interface Campus extends Building {
  buildings: Building[]
}
export type Period = '24h' | '7d' | '30d'
export interface Scope {
  campus: string
  building: string
  period: Period
}
export interface Alert {
  id: string
  building: string
  title: string
  detail: string
  ageHours: number
  severity: 'High' | 'Medium' | 'Low'
  active: boolean
}
export interface Sample {
  label: string
  previous: number
  current: number
}
export interface Summary {
  kWh: number
  kW: number
  cost: number
  anomalies: number
}
export interface Snapshot {
  source: 'synthetic'
  asOf: string
  current: Summary
  previous: Summary
  series: Sample[]
  usage: (Building & { kWh: number; attention: boolean })[]
  alerts: Alert[]
}
export interface EnergyService {
  campuses(): Promise<Campus[]>
  overview(scope: Scope): Promise<Snapshot>
}
