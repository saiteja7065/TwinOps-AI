import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import * as Dropdown from '@radix-ui/react-dropdown-menu'
import {
  Bell,
  Building2,
  ChevronRight,
  ChevronDown,
  FlaskConical,
  GraduationCap,
  Menu,
  Moon,
  PanelLeft,
  Settings,
  Sun,
  ArrowLeft,
  CircleHelp,
  House,
  Check,
} from 'lucide-react'
import type { EnergyService, Scope } from '../api/contracts'
import { usePreference } from '../hooks/usePreference'
import { Dashboard } from '../dashboard/Dashboard'
import { Alerts } from '../dashboard/Alerts'
import { Campus } from '../dashboard/Campus'
import { Panel, Select, Feedback } from '../shared/ui'
import { routes } from './routes'

function Sidebar({ close, count }: { close?: () => void; count: number }) {
  return (
    <div className="sidebar">
      <Link to="/" className="brand" aria-label="TwinOps AI overview" onClick={close}>
        <img src="/mark.svg" width="36" height="36" alt="" />
        <span>
          TwinOps <b>AI</b>
        </span>
      </Link>
      <nav aria-label="Main navigation">
        {routes.map(({ name, path, icon: Icon, group }) => (
          <div key={path} className={path === '/settings' ? 'settings-link' : ''}>
            {group && <div className="group-name">{group}</div>}
            <NavLink to={path} end title={name} aria-label={name} onClick={close}>
              <Icon size={19} />
              <span>{name}</span>
              {path === '/anomalies' && count > 0 && <b>{count}</b>}
            </NavLink>
          </div>
        ))}
      </nav>
      <div className="side-foot">
        <span className="dot" /> <span>Demo workspace</span>
      </div>
    </div>
  )
}

export function App({ service }: { service: EnergyService }) {
  const [dark, setDark] = usePreference('twinops.dark')
  const [compact, setCompact] = usePreference('twinops.compact')
  const [panel, setPanel] = useState<'nav' | 'alerts' | 'about' | null>(null)
  const [read, setRead] = useState<string[]>([])
  const [scope, setScope] = useState<Scope>({ campus: 'main', building: 'all', period: '24h' })
  const path = useLocation().pathname
  const page = routes.find((item) => item.path === path)
  const sites = useQuery({ queryKey: ['campuses'], queryFn: () => service.campuses() })
  const site = sites.data?.find((item) => item.id === scope.campus)
  const choices = [{ id: 'all', name: 'All buildings' }, ...(site?.buildings ?? [])]
  const selected = choices.find((item) => item.id === scope.building)
  const query = useQuery({
    queryKey: ['overview', scope] as const,
    queryFn: ({ queryKey }) => service.overview(queryKey[1]),
    enabled: !!site && !!selected,
    // Never substitute another filter's snapshot, even within one campus.
    placeholderData: () => undefined,
  })
  const data = site && selected && !query.isPlaceholderData ? query.data : undefined
  const updating = sites.isFetching || query.isFetching
  const failed = sites.isError || query.isError
  const unread = data?.alerts.filter((item) => !read.includes(item.id)) ?? []
  const selectBuilding = (building: string) => setScope({ ...scope, building })
  const count = data?.current.anomalies ?? 0
  const themeLabel = dark ? 'Switch to light theme' : 'Switch to dark theme'
  const themeButton = (
    <button
      className="icon-btn"
      title={themeLabel}
      aria-label={themeLabel}
      onClick={() => setDark(!dark)}
    >
      {dark ? <Sun /> : <Moon />}
    </button>
  )
  const synthetic = (
    <span className="badge">
      <FlaskConical size={13} />
      Synthetic data
    </span>
  )
  const close = () => setPanel(null)
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  }, [dark])
  useEffect(() => {
    document.title = (page?.name ?? 'Page not found') + ' · TwinOps AI'
  }, [page])

  return (
    <div className={'shell ' + (compact ? 'compact' : '')}>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <aside>
        <Sidebar count={count} />
      </aside>
      <div className="workspace">
        <header className="topbar">
          <button
            aria-label={compact ? 'Expand sidebar' : 'Collapse sidebar'}
            className="icon-btn desktop-toggle"
            onClick={() => setCompact(!compact)}
          >
            <PanelLeft />
          </button>
          <button
            aria-label="Open navigation"
            className="icon-btn mobile-toggle"
            onClick={() => setPanel('nav')}
          >
            <Menu />
          </button>
          <nav className="crumbs" aria-label="Breadcrumb">
            <Link aria-label="Home" to="/">
              <House size={16} />
            </Link>
            <ChevronRight size={14} />
            <span aria-current="page">{page?.name ?? 'Unknown'}</span>
          </nav>
          <div className="selectors">
            {site && (
              <>
                <Select
                  label="Campus"
                  options={sites.data!}
                  value={site.id}
                  icon={GraduationCap}
                  onSelect={(campus) => setScope({ ...scope, campus, building: 'all' })}
                />
                <Select
                  label="Building"
                  value={scope.building}
                  options={choices}
                  icon={Building2}
                  onSelect={selectBuilding}
                />
              </>
            )}
          </div>
          <div className="tools">
            {themeButton}
            <button
              className="icon-btn relative"
              aria-label={'Notifications, ' + unread.length + ' unread'}
              onClick={() => setPanel('alerts')}
            >
              <Bell />
              {unread.length > 0 && <i />}
            </button>
            <Dropdown.Root>
              <Dropdown.Trigger className="profile" aria-label="User profile">
                <span>AM</span>
                <ChevronDown size={14} />
              </Dropdown.Trigger>
              <Dropdown.Portal>
                <Dropdown.Content className="popup" align="end" sideOffset={10}>
                  <div className="profile-name">
                    Alex Morgan<small>Facility manager · Demo profile</small>
                  </div>
                  <Dropdown.Item asChild>
                    <Link to="/settings">
                      <Settings size={16} />
                      Settings
                    </Link>
                  </Dropdown.Item>
                  <Dropdown.Item onSelect={() => setPanel('about')}>
                    <CircleHelp size={16} />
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
              element={
                sites.isError && !sites.data ? (
                  <Feedback retry={() => void sites.refetch()}>Unable to load campuses.</Feedback>
                ) : sites.isPending ? (
                  <Feedback loading>Loading synthetic dashboard…</Feedback>
                ) : !site || !selected ? (
                  <Feedback>No buildings available for this selection.</Feedback>
                ) : (
                  <Dashboard
                    {...{ scope, dark, synthetic, selectBuilding, updating, failed }}
                    data={data?.usage.length ? data : undefined}
                    pending={query.isPending || query.isPlaceholderData}
                    retry={() => void (sites.isError ? sites : query).refetch()}
                    campus={site.name}
                    building={selected.name}
                    buildings={site.buildings}
                    changePeriod={(period) => setScope({ ...scope, period })}
                    showAlerts={() => setPanel('alerts')}
                  />
                )
              }
            />
            {routes.slice(1).map(({ path: to, name, info, icon: Icon }) => (
              <Route
                key={to}
                path={to}
                element={
                  <>
                    <div className="page-title">
                      <h1>{name}</h1>
                      {synthetic}
                    </div>
                    {to === '/settings' ? (
                      <section className="card preferences">
                        <h2>Appearance</h2>
                        <p>{info}</p>
                        <div>
                          Theme · {dark ? 'Dark' : 'Light'}
                          {themeButton}
                        </div>
                        <div>
                          Sidebar
                          <button className="select-btn" onClick={() => setCompact(!compact)}>
                            {compact ? 'Expand' : 'Collapse'}
                          </button>
                        </div>
                      </section>
                    ) : to === '/digital-twin' && site && data ? (
                      <section className="twin-page">
                        <p>Interactive campus preview · Full 3D workspace planned for R0.4</p>
                        <Campus
                          buildings={site.buildings}
                          active={scope.building}
                          select={selectBuilding}
                          data={data}
                          expanded
                        />
                      </section>
                    ) : (
                      <section className="card planned">
                        <Icon size={34} />
                        <h2>{name} is planned</h2>
                        <p>{info}</p>
                        <Link to="/" className="text-btn">
                          <ArrowLeft size={16} />
                          Back to overview
                        </Link>
                      </section>
                    )}
                  </>
                }
              />
            ))}
            <Route
              path="*"
              element={
                <Feedback>
                  Page not found. <Link to="/">Return to overview</Link>
                </Feedback>
              }
            />
          </Routes>
        </main>
      </div>
      {panel === 'nav' && (
        <Panel title="Navigation" side close={close}>
          <Sidebar count={count} close={close} />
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
          <div className="flex items-center justify-between">
            {synthetic}
            <button
              className="text-btn"
              disabled={!unread.length}
              onClick={() => setRead([...read, ...unread.map((a) => a.id)])}
            >
              <Check size={16} />
              Mark all read
            </button>
          </div>
          {data && <Alerts data={data} read={read} onRead={(id) => setRead([...read, id])} />}
        </Panel>
      )}
    </div>
  )
}
