/**
 * A small orthographic projector for massing models made of axis-aligned volumes.
 *
 * Plan coordinates are metres: x runs east, y runs south, height counts storeys.
 * An elevation of 90° is a true plan; lower angles tilt the same model towards the
 * viewer. This draws SVG outlines. It is not a 3D engine and has no depth buffer,
 * so paint order is worked out from separating planes instead.
 */
export interface Rect {
  x: number
  y: number
  w: number
  d: number
}
export interface Volume extends Rect {
  /** Storeys above ground where this volume starts. */
  base?: number
  floors: number
}
export interface SitePlan {
  width: number
  depth: number
  paths: Rect[]
  buildings: Record<string, Volume[]>
}
export interface Camera {
  /** Degrees. Yaw turns the site; elevation tilts it, up to 90 for a plan. */
  yaw: number
  elevation: number
  zoom: number
  /** Plan point held at the centre once zoomed in. */
  x: number
  y: number
}
export type Point = [number, number]

interface Wall {
  face: string
  glass: string
  lit: boolean
}
export interface DrawnBuilding {
  id: string
  volumes: { walls: Wall[]; roof: string; parapet: string }[]
  anchor: Point
  reticle: string
}
export interface Scene {
  ground: string
  paths: string[]
  survey: string
  shadows: string[]
  buildings: DrawnBuilding[]
  /** 0 in plan, approaching 1 as the view tilts down. */
  rise: number
  /** Convert a screen drag into plan metres. */
  toPlan: (dx: number, dy: number) => Point
}

const STOREY = 5.4 // metres; exaggerated so storeys still read at small sizes
const radians = Math.PI / 180
const top = (v: Volume) => (v.base ?? 0) + v.floors
const corners = ({ x, y, w, d }: Rect, inset = 0): Point[] => [
  [x + inset, y + inset],
  [x + w - inset, y + inset],
  [x + w - inset, y + d - inset],
  [x + inset, y + d - inset],
]
const path = (points: Point[], close = true) =>
  'M' + points.map(([x, y]) => x.toFixed(1) + ' ' + y.toFixed(1)).join('L') + (close ? 'Z' : '')

function bounds(volumes: Rect[]): Rect {
  const x = Math.min(...volumes.map((v) => v.x))
  const y = Math.min(...volumes.map((v) => v.y))
  return {
    x,
    y,
    w: Math.max(...volumes.map((v) => v.x + v.w)) - x,
    d: Math.max(...volumes.map((v) => v.y + v.d)) - y,
  }
}

/** Convex hull, for the ground shadow swept by a box. */
function hull(points: Point[]): Point[] {
  const sorted = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1])
  const chain = (list: Point[]) => {
    const out: Point[] = []
    for (const p of list) {
      while (out.length > 1) {
        const [a, b] = [out[out.length - 2], out[out.length - 1]]
        if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0) break
        out.pop()
      }
      out.push(p)
    }
    return out.slice(0, -1)
  }
  return [...chain(sorted), ...chain(sorted.reverse())]
}

/**
 * Order volumes from back to front. If a plane separates two boxes, the one on the
 * far side cannot cover the other. Boxes clear of each other both ways need no order.
 */
export function paintOrder<T>(items: T[], box: (item: T) => Volume, yaw: number): T[] {
  const s = Math.sin(yaw * radians)
  const c = Math.cos(yaw * radians)
  const cannotCover = (a: Volume, b: Volume) =>
    top(a) <= (b.base ?? 0) ||
    (s > 0 ? a.x + a.w <= b.x : s < 0 && b.x + b.w <= a.x) ||
    (c > 0 ? a.y + a.d <= b.y : c < 0 && b.y + b.d <= a.y)
  const before = (a: T, b: T) => cannotCover(box(a), box(b)) && !cannotCover(box(b), box(a))
  const waiting = [...items]
  const order: T[] = []
  while (waiting.length) {
    const next = waiting.findIndex((b) => !waiting.some((a) => a !== b && before(a, b)))
    order.push(...waiting.splice(Math.max(next, 0), 1))
  }
  return order
}

export function draw(
  plan: SitePlan,
  camera: Camera,
  { width, height }: { width: number; height: number },
  pad: { left: number; right: number; top: number; bottom: number },
): Scene {
  const c = Math.cos(camera.yaw * radians)
  const s = Math.sin(camera.yaw * radians)
  const flat = Math.sin(camera.elevation * radians)
  const rise = Math.cos(camera.elevation * radians)
  const flatten = (x: number, y: number, z = 0): Point => [
    x * c - y * s,
    (x * s + y * c) * flat - z * STOREY * rise,
  ]

  const site: Rect = { x: 0, y: 0, w: plan.width, d: plan.depth }
  const extent = [
    ...corners(site).map(([x, y]) => flatten(x, y)),
    ...Object.values(plan.buildings)
      .flat()
      .flatMap((v) => corners(v).map(([x, y]) => flatten(x, y, top(v)))),
  ]
  const range = (axis: 0 | 1) => {
    const values = extent.map((p) => p[axis])
    return [Math.min(...values), Math.max(...values)]
  }
  const [[left, right], [upper, lower]] = [range(0), range(1)]
  const across = Math.max(40, width - pad.left - pad.right)
  const down = Math.max(40, height - pad.top - pad.bottom)
  const fit = Math.min(across / (right - left), down / (lower - upper))
  const scale = fit * camera.zoom
  const hold = Math.min(1, Math.max(0, (camera.zoom - 1) * 2))
  const focus = flatten(camera.x, camera.y)
  const cx = (left + right) / 2 + (focus[0] - (left + right) / 2) * hold
  const cy = (upper + lower) / 2 + (focus[1] - (upper + lower) / 2) * hold
  const at = (x: number, y: number, z = 0): Point => {
    const [u, v] = flatten(x, y, z)
    return [pad.left + across / 2 + (u - cx) * scale, pad.top + down / 2 + (v - cy) * scale]
  }
  const turnBack = (u: number, v: number): Point => [u * c + v * s, v * c - u * s]

  const sides: { nx: number; ny: number; ends: (v: Rect) => [Point, Point] }[] = [
    { nx: 0, ny: 1, ends: (v) => [corners(v)[3], corners(v)[2]] },
    { nx: 1, ny: 0, ends: (v) => [corners(v)[2], corners(v)[1]] },
    { nx: 0, ny: -1, ends: (v) => [corners(v)[1], corners(v)[0]] },
    { nx: -1, ny: 0, ends: (v) => [corners(v)[0], corners(v)[3]] },
  ]
  const facing = sides.filter(({ nx, ny }) => nx * s + ny * c > 0.01)

  function wall(v: Volume, [a, b]: [Point, Point], lit: boolean): Wall {
    const along = (t: number, z: number) =>
      at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z)
    const base = v.base ?? 0
    const length = Math.hypot(b[0] - a[0], b[1] - a[1])
    const bays = Math.max(1, Math.round(length / 6.5))
    const pier = 0.9 / length
    let glass = ''
    for (let floor = base; floor < top(v); floor++)
      for (let bay = 0; bay < bays; bay++) {
        const from = bay / bays + pier
        const to = (bay + 1) / bays - pier
        glass += path([
          along(from, floor + 0.28),
          along(to, floor + 0.28),
          along(to, floor + 0.8),
          along(from, floor + 0.8),
        ])
      }
    return {
      face: path([along(0, base), along(1, base), along(1, top(v)), along(0, top(v))]),
      glass,
      lit,
    }
  }

  function building(id: string, volumes: Volume[]): DrawnBuilding {
    const tallest = volumes.reduce((best, v) => (top(v) > top(best) ? v : best))
    const around = bounds(volumes)
    const arm = 9
    const reticle = corners(around, -6)
      .map(([x, y], i) => {
        const sx = i === 0 || i === 3 ? arm : -arm
        const sy = i < 2 ? arm : -arm
        return path([at(x + sx, y), at(x, y), at(x, y + sy)], false)
      })
      .join('')
    return {
      id,
      volumes: paintOrder(volumes, (v) => v, camera.yaw).map((v) => ({
        // The sheet is lit from the upper left, whichever way the site is turned.
        walls: facing.map((side) => wall(v, side.ends(v), side.nx * c - side.ny * s < 0)),
        roof: path(corners(v).map(([x, y]) => at(x, y, top(v)))),
        parapet: path(corners(v, 1.6).map(([x, y]) => at(x, y, top(v)))),
      })),
      anchor: at(tallest.x + tallest.w / 2, tallest.y + tallest.d / 2, top(tallest)),
      reticle,
    }
  }

  let survey = ''
  for (let x = 20; x < plan.width; x += 20)
    for (let y = 20; y < plan.depth; y += 20)
      survey +=
        path([at(x - 1.3, y), at(x + 1.3, y)], false) +
        path([at(x, y - 1.3), at(x, y + 1.3)], false)

  const onGround = (rect: Rect) => path(corners(rect).map(([x, y]) => at(x, y)))
  return {
    ground: onGround(site),
    paths: plan.paths.map(onGround),
    survey,
    shadows: Object.values(plan.buildings)
      .flat()
      .filter((v) => !v.base)
      .map((v) => {
        const [sx, sy] = turnBack(3.6 * v.floors, -1.5 * v.floors)
        const foot = corners(v)
        return path(
          hull(
            [...foot, ...foot.map(([x, y]): Point => [x + sx, y + sy])].map(([x, y]) => at(x, y)),
          ),
        )
      }),
    buildings: paintOrder(
      Object.entries(plan.buildings),
      ([, volumes]) => ({ ...bounds(volumes), floors: Math.max(...volumes.map(top)) }),
      camera.yaw,
    ).map(([id, volumes]) => building(id, volumes)),
    rise,
    toPlan: (dx, dy) => turnBack(dx / scale, dy / scale / Math.max(flat, 0.2)),
  }
}

export const centreOf = (volumes: Volume[]): Point => {
  const { x, y, w, d } = bounds(volumes)
  return [x + w / 2, y + d / 2]
}
