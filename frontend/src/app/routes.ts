import {
  LayoutDashboard,
  Box,
  Zap,
  ChartNoAxesCombined,
  TriangleAlert,
  FlaskConical,
  SlidersHorizontal,
  ClipboardList,
  MessageSquareText,
  FileChartColumn,
  Settings,
  type LucideIcon,
} from 'lucide-react'

export type Release = 'R0' | 'R1' | 'R2' | 'R3'
export interface RouteInfo {
  name: string
  path: string
  icon: LucideIcon
  group?: string
  info: string
  /** Scope and sequence from the frozen SRS. Present only while a module is unbuilt. */
  plan?: Partial<Record<Release, string[]>>
  /** Where the closest working capability lives today. */
  today?: string
}

export const routes: RouteInfo[] = [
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
    // SRS module 05
    plan: {
      R1: [
        'Historical trends',
        'Asset filters',
        'Electricity and HVAC analytics',
        'Cost analysis',
        'Status and alerts',
      ],
      R3: ['Solar and battery analytics', 'Water and gas monitoring'],
    },
    today: 'Readings by interval are in the overview, under Table.',
  },
  {
    name: 'Forecasting',
    path: '/forecasting',
    icon: ChartNoAxesCombined,
    group: 'Intelligence',
    info: 'Compare baseline and model forecasts against observed demand.',
    // SRS module 07
    plan: {
      R0: ['Statistical baselines', 'XGBoost model'],
      R1: [
        'Next-hour forecast',
        'Next-24-hour forecast',
        'Weather and time features',
        'Evaluation and versioning',
      ],
      R2: ['Prediction intervals'],
      R3: ['Weekly and monthly forecasts', 'Deep learning experiments'],
    },
  },
  {
    name: 'Anomalies',
    path: '/anomalies',
    icon: TriangleAlert,
    info: 'Review unusual usage patterns and investigate possible causes.',
    // SRS module 08
    plan: {
      R0: ['Statistical methods', 'Forecast residuals'],
      R1: [
        'Severity classification',
        'Missing, stale and invalid readings',
        'Asset association',
        'Incident creation',
      ],
      R2: ['Isolation Forest', 'False-positive and accuracy evaluation'],
    },
    today: 'Synthetic alerts are listed by priority in the overview.',
  },
  {
    name: 'Simulation',
    path: '/simulation',
    icon: FlaskConical,
    info: 'Test schedules and compare simulated energy outcomes.',
    // SRS module 10
    plan: {
      R0: ['Basic mathematical model'],
      R1: [
        'Equipment scheduling',
        'Baseline comparison',
        'Saved, repeatable scenarios',
        'Background jobs',
      ],
      R2: ['Thermal model', 'HVAC setpoints', 'BOPTEST integration', 'Comfort constraints'],
      R3: ['Optional EnergyPlus'],
    },
  },
  {
    name: 'Optimization',
    path: '/optimization',
    icon: SlidersHorizontal,
    info: 'Compare operating strategies against comfort and cost constraints.',
    // SRS module 11
    plan: {
      R1: ['Candidate search', 'Energy and cost evaluation', 'Rejection of infeasible strategies'],
      R2: [
        'Comfort and equipment constraints',
        'Uncertainty',
        'SciPy and OR-Tools solvers',
        'Baseline comparison',
      ],
      R3: ['Model predictive control', 'Multi-resource optimization'],
    },
  },
  {
    name: 'Incidents',
    path: '/incidents',
    icon: ClipboardList,
    group: 'Operations',
    info: 'Track investigations, ownership and resolution history.',
    // SRS module 14
    plan: {
      R1: [
        'Automatic and manual creation',
        'Severity and priority',
        'Assignment',
        'Acknowledge, investigate, resolve',
        'In-app notifications',
      ],
      R2: ['Maintenance history', 'Comments and evidence', 'Email notifications', 'Escalation'],
    },
  },
  {
    name: 'AI Assistant',
    path: '/assistant',
    icon: MessageSquareText,
    info: 'Ask questions about authorized building data and review supporting evidence.',
    // SRS module 12
    plan: {
      R1: [
        'Natural language queries',
        'Authorized building data',
        'Forecast and analytics tools',
        'Evidence-backed explanations',
        'Streaming answers',
      ],
      R2: ['Anomaly investigation', 'Authorized simulations', 'Multi-step workflows'],
      R3: ['Optional MCP tools'],
    },
  },
  {
    name: 'Reports',
    path: '/reports',
    icon: FileChartColumn,
    info: 'Prepare energy and incident reports for your team.',
    // SRS module 15
    plan: {
      R1: [
        'Energy reports',
        'Forecast and anomaly reports',
        'Scenario comparisons',
        'CSV exports',
        'Security and operational audit',
      ],
      R2: ['PDF exports', 'ML benchmark dashboard', 'Optimization reports', 'Data quality reports'],
    },
    today: 'CSV export of interval readings works in the overview.',
  },
  {
    name: 'Settings',
    path: '/settings',
    icon: Settings,
    info: 'Manage display preferences for this device.',
  },
]
