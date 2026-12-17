import {
  LayoutDashboard,
  Box,
  Zap,
  ChartNoAxesCombined,
  TriangleAlert,
  FlaskConical,
  SlidersHorizontal,
  ClipboardList,
  Sparkles,
  FileChartColumn,
  Settings,
} from 'lucide-react'

export const routes = [
  { name: 'Overview', path: '/', icon: LayoutDashboard, group: 'Workspace', info: '' },
  {
    name: 'Digital Twin',
    path: '/digital-twin',
    icon: Box,
    info: 'Explore the spatial relationship between buildings, floors and meters.',
  },
  {
    name: 'Energy Monitoring',
    path: '/energy',
    icon: Zap,
    info: 'Inspect meter readings and compare energy usage across your campus.',
  },
  {
    name: 'Forecasting',
    path: '/forecasting',
    icon: ChartNoAxesCombined,
    group: 'Intelligence',
    info: 'Compare baseline and model forecasts against observed demand.',
  },
  {
    name: 'Anomalies',
    path: '/anomalies',
    icon: TriangleAlert,
    info: 'Review unusual usage patterns and investigate possible causes.',
  },
  {
    name: 'Simulation',
    path: '/simulation',
    icon: FlaskConical,
    info: 'Test schedules and compare simulated energy outcomes.',
  },
  {
    name: 'Optimization',
    path: '/optimization',
    icon: SlidersHorizontal,
    info: 'Compare operating strategies against comfort and cost constraints.',
  },
  {
    name: 'Incidents',
    path: '/incidents',
    icon: ClipboardList,
    group: 'Operations',
    info: 'Track investigations, ownership and resolution history.',
  },
  {
    name: 'AI Assistant',
    path: '/assistant',
    icon: Sparkles,
    info: 'Ask questions about authorized building data and review supporting evidence.',
  },
  {
    name: 'Reports',
    path: '/reports',
    icon: FileChartColumn,
    info: 'Prepare energy and incident reports for your team.',
  },
  {
    name: 'Settings',
    path: '/settings',
    icon: Settings,
    info: 'Manage display preferences for this device.',
  },
]
