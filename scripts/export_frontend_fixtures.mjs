// Runs the accepted frontend demo code, unmodified, and records what it calculates.
// The backend tests compare the seeded database with this file. Run from the repository root:
//   node scripts/export_frontend_fixtures.mjs
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const demo = 'frontend/src/demo'
const { buildSync } = createRequire(new URL('../frontend/package.json', import.meta.url))('esbuild')
const { outputFiles } = buildSync({
  stdin: {
    contents: ['fixtures', 'service', 'sitePlans'].map((f) => `export * from './${f}'`).join('\n'),
    resolveDir: demo,
  },
  bundle: true,
  format: 'esm',
  platform: 'node',
  write: false,
})
const code = Buffer.from(outputFiles[0].contents).toString('base64')
const { alerts, campuses, overview, sitePlan } = await import(`data:text/javascript;base64,${code}`)

const selections = []
for (const { id: campus, buildings } of campuses)
  for (const building of ['all', ...buildings.map((b) => b.id)])
    for (const period of ['24h', '7d', '30d']) {
      const { current, previous, series, usage, alerts: listed, asOf } = overview({ campus, building, period })
      selections.push({
        campus, building, period, asOf, current, previous, series,
        usage: usage.map(({ id, kWh, attention }) => ({ id, kWh, attention })),
        alerts: listed.map((a) => a.id),
      })
    }

const sources = Object.fromEntries(
  ['fixtures.ts', 'service.ts', 'sitePlans.ts'].map((name) => {
    const text = readFileSync(`${demo}/${name}`, 'utf8').replaceAll('\r\n', '\n')
    return [name, createHash('sha256').update(text).digest('hex')]
  }),
)
const plans = Object.fromEntries(campuses.map((c) => [c.id, sitePlan(c)]))
const target = 'backend/tests/data/frontend_fixtures.json'
writeFileSync(target, JSON.stringify({ sources, campuses, alerts, plans, selections }, null, 1) + '\n')
console.log(`Wrote ${selections.length} selections to ${target}`)
