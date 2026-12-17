import type { Campus } from '../api/contracts'
import type { SitePlan, Volume } from '../twin/projection'

// Invented geometry for the demo campuses. Nothing here is surveyed or to scale,
// and storey counts are illustrative. Real asset geometry arrives with FR-03 and FR-06.
const plans: Record<string, SitePlan> = {
  main: {
    width: 216,
    depth: 160,
    paths: [
      { x: 0, y: 84, w: 216, d: 9 },
      { x: 112, y: 0, w: 9, d: 160 },
    ],
    buildings: {
      a: [
        { x: 18, y: 16, w: 78, d: 25, floors: 5 },
        { x: 18, y: 41, w: 25, d: 31, floors: 3 },
        { x: 58, y: 23, w: 20, d: 11, base: 5, floors: 0.6 },
      ],
      b: [
        { x: 136, y: 14, w: 62, d: 54, floors: 2 },
        { x: 146, y: 22, w: 42, d: 37, base: 2, floors: 2 },
      ],
      c: [
        { x: 14, y: 106, w: 86, d: 22, floors: 3 },
        { x: 46, y: 128, w: 24, d: 20, floors: 2 },
        { x: 76, y: 111, w: 14, d: 11, base: 3, floors: 0.6 },
      ],
      d: [
        { x: 138, y: 106, w: 34, d: 32, floors: 4 },
        { x: 172, y: 114, w: 26, d: 24, floors: 2 },
      ],
    },
  },
  north: {
    width: 216,
    depth: 160,
    paths: [
      { x: 0, y: 82, w: 216, d: 9 },
      { x: 118, y: 0, w: 9, d: 82 },
      { x: 98, y: 91, w: 9, d: 69 },
    ],
    buildings: {
      e: [
        { x: 16, y: 14, w: 22, d: 56, floors: 4 },
        { x: 38, y: 14, w: 44, d: 22, floors: 4 },
        { x: 82, y: 14, w: 22, d: 56, floors: 3 },
      ],
      f: [
        { x: 140, y: 16, w: 60, d: 26, floors: 2 },
        { x: 140, y: 42, w: 30, d: 24, floors: 3 },
      ],
      g: [
        { x: 16, y: 102, w: 64, d: 44, floors: 2 },
        { x: 26, y: 110, w: 30, d: 26, base: 2, floors: 1 },
      ],
      h: [
        { x: 126, y: 104, w: 44, d: 42, floors: 2 },
        { x: 170, y: 113, w: 24, d: 24, floors: 1 },
      ],
    },
  },
}

/** Campuses without drawn geometry get a plain grid, so every building stays selectable. */
function grid({ buildings }: Campus): SitePlan {
  const columns = Math.max(2, Math.ceil(Math.sqrt(buildings.length)))
  const rows = Math.max(1, Math.ceil(buildings.length / columns))
  return {
    width: columns * 80,
    depth: rows * 72,
    paths: [],
    buildings: Object.fromEntries(
      buildings.map(({ id }, i): [string, Volume[]] => [
        id,
        [
          {
            x: (i % columns) * 80 + 18,
            y: Math.floor(i / columns) * 72 + 18,
            w: 44,
            d: 36,
            floors: 3,
          },
        ],
      ]),
    ),
  }
}

export function sitePlan(campus: Campus): SitePlan {
  const plan = plans[campus.id]
  if (!plan || !campus.buildings.every(({ id }) => plan.buildings[id])) return grid(campus)
  // Draw only buildings the service returned; a drawing must never add assets.
  return {
    ...plan,
    buildings: Object.fromEntries(campus.buildings.map(({ id }) => [id, plan.buildings[id]])),
  }
}
