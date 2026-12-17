import {
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
} from 'react'
import type { Campus as Site } from '../api/contracts'
import type { Health } from '../dashboard/analysis'
import { sitePlan } from '../demo/sitePlans'
import { number, share } from '../shared/format'
import { Plate, Priority } from '../shared/ui'
import { draw, type Camera } from './projection'

export type Overlay = 'status' | 'energy'
/** The overview keeps one calm, fixed view of the site. */
export const overviewCamera: Camera = { yaw: 23, elevation: 30, zoom: 1, x: 0, y: 0 }

function useSize() {
  const ref = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ width: 420, height: 260 })
  useLayoutEffect(() => {
    const element = ref.current
    if (!element) return
    const measure = () =>
      setSize({ width: element.clientWidth || 420, height: element.clientHeight || 260 })
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  return [ref, size] as const
}

interface Props {
  site: Site
  plates: Record<string, string>
  active: string
  select: (id: string) => void
  /** Campus-wide readings. Absent while they load; controls stay usable. */
  health: Map<string, Health>
  camera?: Camera
  overlay?: Overlay
  /** Full names and values on the labels, for the workspace. */
  detailed?: boolean
  onPan?: (dx: number, dy: number) => void
  /** Explains the active overlay, beside the selection. */
  legend?: ReactNode
  children?: ReactNode
}

/** Selectable site drawing. Illustrative massing, not a 3D engine or a survey. */
export function Campus({
  site,
  plates,
  active,
  select,
  health,
  camera = overviewCamera,
  overlay = 'status',
  detailed = false,
  onPan,
  legend,
  children,
}: Props) {
  const [frame, size] = useSize()
  const selectedBlock = useRef<SVGGElement>(null)
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null)
  const prefix = useId()
  const plan = useMemo(() => sitePlan(site), [site])
  const named = detailed && size.width > 560
  const scene = draw(
    plan,
    camera,
    size,
    detailed
      ? { left: 24, right: 56, top: 92, bottom: 40 }
      : { left: 10, right: 10, top: 30, bottom: 10 },
  )
  const all = active === 'all'
  const total = [...health.values()].reduce((sum, b) => sum + b.kWh, 0)
  const highest = Math.max(...[...health.values()].map((b) => b.kWh), 0)
  const attention = [...health.values()].filter((b) => b.open.length).length
  const selected = site.buildings.find((b) => b.id === active)
  const open = health.get(active)?.open.length
  const count = site.buildings.length
  // Grey means nothing is open only once alerts have loaded, so say when they have not.
  const state = !health.size
    ? 'alerts not loaded'
    : selected && open
      ? open + ' open'
      : !selected && attention
        ? attention + ' with open alerts'
        : 'no open alerts'

  const pan = onPan && {
    onPointerDown: (e: PointerEvent) => {
      const control = (e.target as Element).closest('button')
      if (e.button === 0 && !control) drag.current = { x: e.clientX, y: e.clientY, moved: false }
    },
    onPointerMove: (e: PointerEvent<HTMLDivElement>) => {
      const from = drag.current
      if (!from) return
      const [dx, dy] = [e.clientX - from.x, e.clientY - from.y]
      if (!from.moved && Math.hypot(dx, dy) < 4) return
      if (!from.moved) e.currentTarget.setPointerCapture(e.pointerId)
      drag.current = { x: e.clientX, y: e.clientY, moved: true }
      onPan(...scene.toPlan(-dx, -dy))
    },
    // Keep the flag through the click that follows, so a drag never selects a building.
    onPointerUp: () => setTimeout(() => (drag.current = null)),
    onPointerCancel: () => (drag.current = null),
  }
  const choose = (id: string) => {
    if (!drag.current?.moved) select(id === active ? 'all' : id)
  }
  const building = (id: string) => site.buildings.find((b) => b.id === id)!

  return (
    <>
      <div
        className={'map' + (detailed ? ' detailed' : '') + (onPan ? ' pannable' : '')}
        ref={frame}
        {...pan}
      >
        {children}
        <svg
          width={size.width}
          height={size.height}
          role="group"
          aria-label="Synthetic campus. Select a building to filter."
        >
          <path className="plinth" d={scene.plinth} />
          <path className="ground" d={scene.ground} />
          <path className="paving" d={scene.paving} />
          {scene.paths.map((d, i) => (
            <path key={i} className="footpath" d={d} />
          ))}
          <path className="survey" d={scene.survey} />
          <g className="cast">
            {scene.shadows.map((d, i) => (
              <path key={i} d={d} />
            ))}
          </g>
          <g className="trees" aria-hidden>
            {scene.trees.map(({ point: [x, y], radius }, index) => (
              <g key={index} transform={`translate(${x},${y}) scale(${radius})`}>
                <ellipse cx=".46" cy="-.1" rx="1.2" ry=".69" className="tree-shadow" />
                <circle cy={-scene.rise} r="1" />
                <circle cx="-.25" cy={-scene.rise - 0.18} r=".73" className="crown" />
              </g>
            ))}
          </g>
          {scene.buildings.map(({ id, volumes, reticle }) => {
            const item = health.get(id)
            const on = id === active
            const level = item && highest ? Math.max(1, Math.ceil((item.kWh / highest) * 5)) : 0
            return (
              <g
                key={id}
                ref={on ? selectedBlock : undefined}
                className={
                  'block' +
                  (on ? ' selected' : all ? '' : ' quiet') +
                  (overlay === 'energy' && level ? ' tinted' : '') +
                  (overlay === 'status' && item?.worst ? ' flagged ' + item.worst : '')
                }
                style={level ? ({ '--tint': `var(--ramp-${level})` } as CSSProperties) : undefined}
                role="button"
                tabIndex={0}
                aria-label={building(id).name}
                aria-pressed={on}
                aria-describedby={prefix + id}
                onClick={() => choose(id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    choose(id)
                  }
                }}
              >
                <desc id={prefix + id}>
                  {item
                    ? number(item.kWh) +
                      ' kWh. ' +
                      (item.open.length ? item.open.length + ' open alerts.' : 'No open alerts.')
                    : 'Readings not loaded.'}
                </desc>
                {on && <path className="reticle" d={reticle} />}
                {volumes.map(({ walls, roof, parapet, skylights, seams }, i) => (
                  <g key={i}>
                    {walls.map(({ face, glass, lit, lintels }, j) => (
                      <g key={j} className={lit ? 'lit' : 'shade'}>
                        <path className="wall" d={face} />
                        <path className="glass" d={glass} />
                        <path className="lintels" d={lintels} />
                      </g>
                    ))}
                    <path className="roof" d={roof} />
                    <path className="parapet" d={parapet} />
                    {skylights && (
                      <>
                        <path className="skylights" d={skylights} />
                        <path className="seams" d={seams} />
                      </>
                    )}
                  </g>
                ))}
              </g>
            )
          })}
          <g className="leaders">
            {scene.buildings.map(({ id, anchor: [x, y] }) => (
              <path
                key={id}
                className={all || id === active ? '' : 'quiet'}
                d={`M${x.toFixed(1)} ${y.toFixed(1)}v${(-lift(detailed) * scene.rise).toFixed(1)}`}
              />
            ))}
          </g>
        </svg>
        <div className="markers" aria-hidden>
          {scene.buildings.map(({ id, anchor: [x, y] }) => {
            const item = health.get(id)
            return (
              <div
                key={id}
                className={
                  'marker' +
                  (id === active ? ' selected' : all ? '' : ' quiet') +
                  (named ? ' named' : '')
                }
                style={{
                  left: x,
                  top: y - lift(detailed) * scene.rise,
                  translate: '-50% ' + (-50 - 50 * Math.min(1, scene.rise * 1.6)) + '%',
                }}
                onClick={() => choose(id)}
              >
                <Plate>{plates[id]}</Plate>
                {named && <span className="marker-name">{building(id).name}</span>}
                {overlay === 'energy' && item && detailed ? (
                  <span className="marker-value">{share(item.kWh, total)}</span>
                ) : (
                  item?.worst && (
                    <span className="marker-value">
                      <Priority level={item.worst} />
                      {item.open.length}
                    </span>
                  )
                )}
              </div>
            )
          })}
        </div>
      </div>
      <div className="map-status">
        <span>
          <b>{selected?.name ?? count + (count === 1 ? ' building' : ' buildings')}</b>, {state}
        </span>
        {selected && (
          <button
            className="text-btn"
            onClick={() => {
              selectedBlock.current?.focus()
              select('all')
            }}
          >
            Reset selection
          </button>
        )}
        {legend}
      </div>
    </>
  )
}

const lift = (detailed: boolean) => (detailed ? 46 : 15)
