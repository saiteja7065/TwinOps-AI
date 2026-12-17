import type { Alert, Campus } from '../api/contracts'

export const campuses: Campus[] = [
  {
    id: 'main',
    name: 'Main Campus',
    buildings: [
      { id: 'a', name: 'Engineering Block' },
      { id: 'b', name: 'Central Library' },
      { id: 'c', name: 'Science Centre' },
      { id: 'd', name: 'Administration' },
    ],
  },
  {
    id: 'north',
    name: 'North Campus',
    buildings: [
      { id: 'e', name: 'Research Centre' },
      { id: 'f', name: 'Design Studio' },
      { id: 'g', name: 'Student Centre' },
      { id: 'h', name: 'Lecture Hall' },
    ],
  },
]

export const alerts: Alert[] = [
  {
    id: '01',
    building: 'a',
    title: 'Unusual power spike',
    severity: 'High',
    ageHours: 0.2,
    active: true,
    detail:
      'The lab circuit exceeded its synthetic demand threshold of 85 kW. Check the equipment schedule before investigating further.',
  },
  {
    id: '02',
    building: 'b',
    title: 'HVAC running after hours',
    severity: 'Medium',
    ageHours: 0.7,
    active: true,
    detail: 'Cooling continued past the scheduled closing time in the east reading room.',
  },
  {
    id: '03',
    building: 'c',
    title: 'Meter connection restored',
    severity: 'Low',
    ageHours: 2,
    active: false,
    detail:
      'The ground floor meter resumed reporting after a 15-minute gap. Missing readings have not been estimated.',
  },
  {
    id: '04',
    building: 'a',
    title: 'High standby load',
    severity: 'Medium',
    ageHours: 5,
    active: true,
    detail: 'The workshop circuit drew 12 kW while the lab was unoccupied.',
  },
  {
    id: '05',
    building: 'd',
    title: 'Load returned to normal',
    severity: 'Low',
    ageHours: 33,
    active: false,
    detail: 'Demand fell below the demonstration threshold during the afternoon.',
  },
  {
    id: '06',
    building: 'e',
    title: 'High cooling demand',
    severity: 'High',
    ageHours: 1,
    active: true,
    detail: 'Cooling demand exceeded the synthetic schedule in the materials lab.',
  },
  {
    id: '07',
    building: 'h',
    title: 'Lighting schedule restored',
    severity: 'Low',
    ageHours: 27,
    active: false,
    detail: 'The lighting timer returned to the expected schedule.',
  },
]
