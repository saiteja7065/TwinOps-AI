import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link, Route, Routes, useLocation } from 'react-router-dom'
import * as Dropdown from '@radix-ui/react-dropdown-menu'
import {
  Bell,
  CircleHelp,
  Menu,
  Moon,
  Settings,
  Sun,
  FlaskConical,
  GraduationCap,
  Building2,
  CalendarDays,
} from 'lucide-react'
import type { EnergyService, Period, Scope } from '../api/contracts'
import { Alerts } from '../dashboard/Alerts'
import { health } from '../dashboard/analysis'
import { Dashboard } from '../dashboard/Dashboard'
import { usePreference } from '../hooks/usePreference'
import { plateCodes, ranges } from '../shared/format'
import { Failure, Feedback, NotLoaded, Panel, Select, Switch } from '../shared/ui'
import { Workspace } from '../twin/Workspace'
import { Planned } from './Planned'
import { routes } from './routes'
import { Sidebar } from './Sidebar'
import { useReadings } from './useReadings'

const periods = (Object.keys(ranges) as Period[]).map((id) => ({ id, name: ranges[id] }))

export function App({ service }: { service: EnergyService }) {
  const [dark, setDark] = usePreference('twinops.dark')
  const [compact, setCompact] = usePreference('twinops.compact')
  const [panel, setPanel] = useState<'nav' | 'alerts' | 'about' | null>(null)
  const [read, setRead] = useState<string[]>([])
  const [scope, setScope] = useState<Scope>({ campus: 'main', building: 'all', period: '24h' })
  const path = useLocation().pathname
  const page = routes.find((item) => item.path === path)
  const readingsFor = useReadings(service, scope)
  const { sites, site, choices, selected, data, campus, pending, updating, failed } = readingsFor
  const plates = useMemo(() => plateCodes(site?.buildings ?? []), [site])
  const byBuilding = useMemo(() => health(campus), [campus])
  const empty = data?.usage.length === 0
  const readings = empty ? undefined : data
  const unread = data?.alerts.filter((item) => !read.includes(item.id)) ?? []
  const selectBuilding = (building: string) => setScope({ ...scope, building })
  const close = () => setPanel(null)
  const themeLabel = dark ? 'Switch to light theme' : 'Switch to dark theme'

  // Set before paint and before charts read their colors from the theme.
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  }, [dark])
  useEffect(() => {
    document.title = (page?.name ?? 'Page not found') + ' · TwinOps AI'
  }, [page])

  const status = pending
    ? 'Loading selected readings…'
    : updating
      ? 'Updating readings…'
      : readings
        ? (failed ? 'Not refreshed since ' : '') + readings.asOf.replace(' · ', ', ')
        : 'No readings'

  // A successful retry removes its button. Restore keyboard position after
  // the refreshed region mounts, unless the user moved elsewhere meanwhile.
  const retryTarget = useRef<{
    scope: Scope
    path: string
    region: 'selection' | 'comparison'
    trigger: Element | null
  } | null>(null)
  const { comparing, uncompared } = readingsFor
  const retry = () => {
    retryTarget.current = {
      scope,
      path,
      region: uncompared ? 'comparison' : 'selection',
      trigger: document.activeElement,
    }
    readingsFor.retry()
  }
  useLayoutEffect(() => {
    const job = retryTarget.current
    if (!job) return
    const moved = document.activeElement !== job.trigger && document.activeElement !== document.body
    if (moved || job.scope !== scope || job.path !== path) {
      retryTarget.current = null
      return
    }
    const comparison = job.region === 'comparison'
    if (comparison ? comparing : pending || updating) return
    retryTarget.current = null
    if (comparison ? uncompared : failed) {
      document.querySelector<HTMLButtonElement>('main [role="alert"] button')?.focus()
    } else {
      document.querySelector<HTMLElement>('[data-refresh="' + job.region + '"]')?.focus()
    }
  }, [scope, path, comparing, pending, updating, failed, uncompared])

  const notice = (failed || readingsFor.uncompared) && (
    <Failure
      of={failed ? 'selection' : 'comparison'}
      cached={!!(failed ? readings : campus)}
      busy={failed ? updating : readingsFor.comparing}
      retry={retry}
    />
  )
  /** Pages that show readings share the same gate, so they load and fail alike. */
  const withSite = (render: (found: NonNullable<typeof site>, building: string) => ReactNode) =>
    sites.isError && !sites.data ? (
      <Feedback retry={retry}>Unable to load campuses.</Feedback>
    ) : sites.isPending ? (
      <Feedback>Loading synthetic dashboard…</Feedback>
    ) : !site || !selected || empty ? (
      <Feedback>No buildings available for this selection.</Feedback>
    ) : (
      render(site, selected.name)
    )

  return (
    <div className={'shell' + (compact ? ' compact' : '')}>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <div className="side">
        <Sidebar count={data?.current.anomalies ?? 0} compact={compact} setCompact={setCompact} />
      </div>
      <div className="desk">
        <header className="title-block">
          <button
            aria-label="Open navigation"
            className="icon-btn mobile-toggle"
            onClick={() => setPanel('nav')}
          >
            <Menu size={18} aria-hidden />
          </button>
          <img className="compact-logo" src="/mark.svg" alt="TwinOps AI" width="26" height="26" />
          <h1>{path === '/' ? 'Energy overview' : (page?.name ?? 'Page not found')}</h1>
          {site && (
            <div className="scope">
              <Select
                label="Campus"
                icon={GraduationCap}
                options={sites.data!}
                value={site.id}
                onSelect={(id) => setScope({ ...scope, campus: id, building: 'all' })}
              />
              <Select
                label="Building"
                icon={Building2}
                value={scope.building}
                options={choices}
                onSelect={selectBuilding}
              />
              <Select
                label="Time range"
                icon={CalendarDays}
                value={scope.period}
                options={periods}
                onSelect={(period) => setScope({ ...scope, period })}
              />
            </div>
          )}
          <div className={'field provenance' + (pending || updating ? ' busy' : '')}>
            <span className="field-label">
              <FlaskConical size={13} aria-hidden />
              Synthetic data, snapshot
            </span>
            <span className="field-value" role="status">
              {status}
            </span>
          </div>
          <div className="tools">
            <button
              className="icon-btn"
              title={themeLabel}
              aria-label={themeLabel}
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun size={18} aria-hidden /> : <Moon size={18} aria-hidden />}
            </button>
            <button
              className="icon-btn"
              aria-label={'Notifications, ' + unread.length + ' unread'}
              onClick={() => setPanel('alerts')}
            >
              <Bell size={17} aria-hidden />
              {unread.length > 0 && <b>{unread.length}</b>}
            </button>
            <Dropdown.Root>
              <Dropdown.Trigger className="profile" aria-label="User profile">
                AM
              </Dropdown.Trigger>
              <Dropdown.Portal>
                <Dropdown.Content className="popup" align="end" sideOffset={6}>
                  <div className="profile-name">
                    Alex Morgan
                    <small>Facility manager, demo profile</small>
                  </div>
                  <Dropdown.Item asChild>
                    <Link to="/settings">
                      <Settings size={15} aria-hidden />
                      Settings
                    </Link>
                  </Dropdown.Item>
                  <Dropdown.Item onSelect={() => setPanel('about')}>
                    <CircleHelp size={15} aria-hidden />
                    About the demo
                  </Dropdown.Item>
                </Dropdown.Content>
              </Dropdown.Portal>
            </Dropdown.Root>
          </div>
        </header>
        <main id="main" tabIndex={-1}>
          <Routes>
            <Route
              path="/"
              element={withSite((found, building) => (
                <Dashboard
                  {...{ scope, plates, dark, pending, updating, failed, notice, selectBuilding }}
                  data={readings}
                  health={byBuilding}
                  site={found}
                  building={building}
                  showAlerts={() => setPanel('alerts')}
                />
              ))}
            />
            <Route
              path="/digital-twin"
              element={withSite((found) => (
                <Workspace
                  {...{ scope, plates, dark, updating, notice }}
                  sites={sites.data!}
                  site={found}
                  data={readings}
                  health={byBuilding}
                  select={(id, building) => setScope({ ...scope, campus: id, building })}
                />
              ))}
            />
            {routes
              .filter((route) => route.plan)
              .map((route) => (
                <Route key={route.path} path={route.path} element={<Planned route={route} />} />
              ))}
            <Route
              path="/settings"
              element={
                <section className="settings">
                  <h2>Appearance</h2>
                  <p>These preferences are saved on this device.</p>
                  <div>
                    <span>Theme</span>
                    <Switch
                      label="Theme"
                      value={dark ? 'dark' : 'light'}
                      options={[
                        { id: 'light', name: 'Light' },
                        { id: 'dark', name: 'Dark' },
                      ]}
                      onChange={(theme) => setDark(theme === 'dark')}
                    />
                  </div>
                  <div className="sidebar-setting">
                    <span>Sidebar</span>
                    <Switch
                      label="Sidebar"
                      value={compact ? 'compact' : 'full'}
                      options={[
                        { id: 'full', name: 'Names and icons' },
                        { id: 'compact', name: 'Icons only' },
                      ]}
                      onChange={(size) => setCompact(size === 'compact')}
                    />
                  </div>
                </section>
              }
            />
            <Route
              path="*"
              element={
                <Feedback>
                  There is no page at this address. <Link to="/">Return to overview</Link>
                </Feedback>
              }
            />
          </Routes>
        </main>
      </div>
      {panel === 'nav' && (
        <Panel title="Navigation" side close={close}>
          <Sidebar count={data?.current.anomalies ?? 0} close={close} />
        </Panel>
      )}
      {panel === 'about' && (
        <Panel title="About the demo" close={close}>
          <p>
            All readings, buildings and alerts are synthetic. The snapshot ends on 16 December 2026
            at 23:59 IST. Estimated cost uses a flat ₹8.50 per kWh. No meter or equipment is
            connected.
          </p>
        </Panel>
      )}
      {panel === 'alerts' && (
        <Panel title="Notifications" close={close}>
          <div className="sheet-bar">
            <span>
              Synthetic alerts for {selected?.id === 'all' ? site?.name : selected?.name},{' '}
              {ranges[scope.period].toLowerCase()}
            </span>
            <button
              className="text-btn"
              disabled={!unread.length}
              onClick={() => setRead([...read, ...unread.map((a) => a.id)])}
            >
              Mark all read
            </button>
          </div>
          {data ? (
            <Alerts
              data={data}
              buildings={site?.buildings ?? []}
              plates={plates}
              read={read}
              onRead={(id) => setRead([...read, id])}
            />
          ) : (
            <NotLoaded what="Alerts" />
          )}
        </Panel>
      )}
    </div>
  )
}
