import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Minus, Plus, RotateCcw, RotateCw, Scan } from 'lucide-react'
import type { Campus as Site, Scope, Snapshot } from '../api/contracts'
import { Timeline } from '../charts/Timeline'
import { Alerts } from '../dashboard/Alerts'
import type { Health } from '../dashboard/analysis'
import { sitePlan } from '../demo/sitePlans'
import { number, priorRanges, share, signed } from '../shared/format'
import { NotLoaded, Plate, Priority, Switch } from '../shared/ui'
import { Campus, type Overlay } from './Campus'
import { centreOf, type Camera } from './projection'
import { useCamera } from './useCamera'

interface Props {
  sites: Site[]
  site: Site
  scope: Scope
  plates: Record<string, string>
  data?: Snapshot
  health: Map<string, Health>
  dark: boolean
  updating: boolean
  notice: ReactNode
  select: (campus: string, building: string) => void
}

const ZOOM = [1, 1.5, 2.1, 2.8]
const plan = { yaw: 0, elevation: 90 }
const angled = { yaw: 30, elevation: 44 }

export function Workspace(props: Props) {
  const { sites, site, scope, plates, data, health, dark, updating, notice, select } = props
  const [opened, setOpened] = useState<string>()
  const pick = (building: string) => select(site.id, building)
  return (
    <div className="workbench" data-updating={updating && !!data}>
      {notice}
      <Explorer {...{ sites, site, scope, plates, health, select }} />
      {/* A new campus is a new drawing: start again from its own default view. */}
      <Viewport key={site.id} {...{ site, plates, health, pick }} active={scope.building} />
      <Timeline
        {...{ data, plates, dark, opened }}
        period={scope.period}
        buildings={site.buildings}
        selection={JSON.stringify(scope)}
        brief
      />
      <Inspector {...{ site, scope, plates, data, health, opened }} onOpen={setOpened} />
    </div>
  )
}

function Explorer({
  sites,
  site,
  scope,
  plates,
  health,
  select,
}: Pick<Props, 'sites' | 'site' | 'scope' | 'plates' | 'health' | 'select'>) {
  const total = [...health.values()].reduce((sum, b) => sum + b.kWh, 0)
  return (
    <section className="explorer">
      <h2>Sites and buildings</h2>
      <ul>
        {sites.map((s) => {
          const here = s.id === site.id
          return (
            <li key={s.id}>
              <button
                className="branch"
                aria-pressed={here && scope.building === 'all'}
                onClick={() => select(s.id, 'all')}
              >
                <span>{s.name}</span>
                {here && total > 0 && <span className="amount">{number(total)} kWh</span>}
              </button>
              <ul>
                {s.buildings.map((b) => {
                  const item = here ? health.get(b.id) : undefined
                  const on = here && b.id === scope.building
                  return (
                    <li key={b.id}>
                      <button
                        className={'leaf' + (here ? ' rank' : '')}
                        aria-pressed={on}
                        onClick={() => select(s.id, on ? 'all' : b.id)}
                      >
                        {here ? <Plate>{plates[b.id]}</Plate> : <i aria-hidden />}
                        <span>{b.name}</span>
                        {item?.worst && (
                          <span className="leaf-alerts">
                            <Priority level={item.worst} />
                            {item.open.length}
                            <span className="sr-only"> open alerts</span>
                          </span>
                        )}
                        {item && (
                          <span className="amount">
                            {number(item.kWh)}
                            <span className="sr-only"> kWh</span>
                          </span>
                        )}
                      </button>
                    </li>
                  )
                })}
              </ul>
            </li>
          )
        })}
      </ul>
      <p className="note">Floors, rooms and meters join this list in R1.</p>
    </section>
  )
}

function Viewport({
  site,
  plates,
  active,
  health,
  pick,
}: Pick<Props, 'site' | 'plates' | 'health'> & {
  active: string
  pick: (building: string) => void
}) {
  const { width, depth, buildings } = sitePlan(site)
  const centre = { x: width / 2, y: depth / 2 }
  const [overlay, setOverlay] = useState<Overlay>('status')
  const [view, setView] = useState<'angled' | 'plan'>('angled')
  const [turns, setTurns] = useState(0)
  const [zoom, setZoom] = useState(0)
  const [focus, setFocus] = useState(centre)
  const pose = view === 'plan' ? plan : angled
  const target: Camera = {
    yaw: pose.yaw + turns * 90,
    elevation: pose.elevation,
    zoom: ZOOM[zoom],
    ...focus,
  }
  const camera = useCamera(target, { ...plan, zoom: 1, ...centre })
  const centreOn = (id: string) => {
    if (!buildings[id]) return setFocus(centre)
    const [x, y] = centreOf(buildings[id])
    setFocus({ x, y })
  }
  const shares = [...health.values()].map((b) => b.kWh)
  const total = shares.reduce((sum, kWh) => sum + kWh, 0)
  return (
    <section className="viewport" aria-label="Campus drawing">
      <Campus
        site={site}
        plates={plates}
        active={active}
        select={(id) => {
          centreOn(id)
          pick(id)
        }}
        health={health}
        camera={camera}
        overlay={overlay}
        detailed
        onPan={
          zoom
            ? (dx, dy) =>
                setFocus(({ x, y }) => ({
                  x: Math.min(width, Math.max(0, x + dx)),
                  y: Math.min(depth, Math.max(0, y + dy)),
                }))
            : undefined
        }
        legend={
          <div className="key">
            {overlay === 'energy' ? (
              <>
                <span className="ramp" aria-hidden />
                <span>
                  {total
                    ? `${share(Math.min(...shares), total)} to ${share(Math.max(...shares), total)} of campus use`
                    : 'Share of campus use'}
                </span>
              </>
            ) : (
              (['High', 'Medium', 'Low'] as const).map((level) => (
                <span key={level}>
                  <Priority level={level} />
                  {level}
                </span>
              ))
            )}
          </div>
        }
      >
        <div className="viewport-top">
          <Switch
            label="Show"
            showLabel
            value={overlay}
            options={[
              { id: 'status', name: 'Alerts' },
              { id: 'energy', name: 'Energy share' },
            ]}
            onChange={setOverlay}
          />
          <Switch
            label="View"
            showLabel
            value={view}
            options={[
              { id: 'angled', name: 'Angled' },
              { id: 'plan', name: 'Plan' },
            ]}
            onChange={setView}
          />
        </div>
        <p className="viewport-note">
          Synthetic site drawing, not to scale. Connected 3D is planned for R0.4.
        </p>
        <div className="viewport-nav" role="group" aria-label="Drawing view">
          <svg className="north" viewBox="0 0 24 24" width="30" height="30" aria-hidden>
            <path d="M12 1 15.6 12 12 9.8 8.4 12Z" style={{ rotate: camera.yaw + 'deg' }} />
            <text x="12" y="22.5">
              N
            </text>
          </svg>
          <button aria-label="Turn left" title="Turn left" onClick={() => setTurns(turns - 1)}>
            <RotateCcw size={15} aria-hidden />
          </button>
          <button aria-label="Turn right" title="Turn right" onClick={() => setTurns(turns + 1)}>
            <RotateCw size={15} aria-hidden />
          </button>
          <button
            aria-label="Zoom in"
            title="Zoom in"
            aria-disabled={zoom === ZOOM.length - 1}
            onClick={() => {
              if (!zoom) centreOn(active)
              setZoom(Math.min(zoom + 1, ZOOM.length - 1))
            }}
          >
            <Plus size={15} aria-hidden />
          </button>
          <button
            aria-label="Zoom out"
            title="Zoom out"
            aria-disabled={!zoom}
            onClick={() => setZoom(Math.max(zoom - 1, 0))}
          >
            <Minus size={15} aria-hidden />
          </button>
          <button
            aria-label="Fit campus"
            title="Fit campus"
            onClick={() => {
              setZoom(0)
              setTurns(0)
              setFocus(centre)
            }}
          >
            <Scan size={15} aria-hidden />
          </button>
        </div>
      </Campus>
    </section>
  )
}

function Inspector({
  site,
  scope,
  plates,
  data,
  health,
  opened,
  onOpen,
}: Pick<Props, 'site' | 'scope' | 'plates' | 'data' | 'health'> & {
  opened?: string
  onOpen: (id?: string) => void
}) {
  const building = site.buildings.find((b) => b.id === scope.building)
  const total = [...health.values()].reduce((sum, b) => sum + b.kWh, 0)
  const rows = data && [
    ['Total consumption', data.current.kWh, data.previous.kWh, 0, '', ' kWh'] as const,
    ['Current demand', data.current.kW, data.previous.kW, 1, '', ' kW'] as const,
    ['Estimated cost', data.current.cost, data.previous.cost, 0, '₹', ''] as const,
  ]
  return (
    <section className="inspector" aria-busy={!data}>
      <header>
        {building && <Plate>{plates[building.id]}</Plate>}
        <h2>{building?.name ?? site.name}</h2>
        <p>
          {building ? site.name : 'Select a building in the drawing or the list to inspect it.'}
        </p>
      </header>
      {!data || !rows ? (
        <NotLoaded what="Readings" />
      ) : (
        <>
          <dl>
            {rows.map(([label, value, prior, digits, before, after]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>
                  {before + number(value, digits)}
                  <span>{after}</span>
                </dd>
                <dd className="change">
                  {prior ? signed((100 * (value - prior)) / prior, 1) + '%' : signed(value - prior)}
                </dd>
              </div>
            ))}
            {building && (
              <div>
                <dt>Share of campus</dt>
                <dd>{share(data.current.kWh, total)}</dd>
              </div>
            )}
          </dl>
          <p className="note">Change is measured against the {priorRanges[scope.period]}.</p>
          <h3>Alerts</h3>
          <Alerts buildings={site.buildings} {...{ data, plates, opened, onOpen }} />
        </>
      )}
      <Link className="btn" to="/">
        Open in Energy overview
      </Link>
    </section>
  )
}
