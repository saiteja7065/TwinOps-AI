import { expect, test, type Page } from '@playwright/test'
import { intervalOf, intervals } from '../src/dashboard/analysis'
import { overview } from '../src/demo/service'

/*
 * B-01. An alert's tooltip showed whichever interval had the same position in the alert
 * series. These tests hover the rendered markers. Every tooltip must match fixed readings
 * from the synthetic fixtures, and its row in the table, which does not use the chart.
 */

/** One tooltip, line by line: interval, three readings, then its alerts by priority. */
const tip = (interval: string, now: string, before: string, gap: string, ...alerts: string[]) => [
  interval,
  `Current ${now} kWh`,
  `Previous ${before} kWh`,
  `Difference ${gap} kWh`,
  ...alerts,
]
const spike = 'Unusual power spike EB'
const cooling = 'HVAC running after hours CL'
const standby = 'High standby load EB'
const meter = 'Meter connection restored SC'
const settled = 'Load returned to normal AD'

/** What each Main Campus marker must say, oldest first and then in building order. */
const main = {
  'Last 24 hours': [
    tip('18:00', '281.8', '215.0', '+66.9', standby),
    tip('21:00', '161.6', '141.0', '+20.6', meter),
    tip('23:00', '141.6', '131.8', '+9.8', spike, cooling),
    tip('23:00', '141.6', '131.8', '+9.8', spike, cooling),
  ],
  'Last 7 days': [
    tip('15 Dec', '4,211.8', '5,114.7', '−902.9', settled),
    tip('16 Dec', '4,868.0', '4,232.8', '+635.2', spike, cooling, standby, meter),
    tip('16 Dec', '4,868.0', '4,232.8', '+635.2', spike, cooling, standby, meter),
    tip('16 Dec', '4,868.0', '4,232.8', '+635.2', spike, cooling, standby, meter),
  ],
  'Last 30 days': [
    tip('15 Dec', '4,211.8', '3,995.2', '+216.7', settled),
    tip('16 Dec', '4,868.0', '3,917.2', '+950.8', spike, cooling, standby, meter),
    tip('16 Dec', '4,868.0', '3,917.2', '+950.8', spike, cooling, standby, meter),
    tip('16 Dec', '4,868.0', '3,917.2', '+950.8', spike, cooling, standby, meter),
  ],
}
type Range = keyof typeof main
const ranges = Object.keys(main) as Range[]
const pages = { Overview: '/', 'Digital Twin': '/digital-twin' }

/** Each selection gets a new drawing, so wait until the current one has been replaced. */
async function redraw(page: Page, select: () => Promise<void>) {
  await page.locator('.plot').evaluate((plot) => plot.setAttribute('data-old', ''))
  await select()
  await expect(page.locator('.plot:not([data-old]) svg')).toBeVisible()
}
const choose = (page: Page, field: string, option: string) =>
  redraw(page, async () => {
    await page.getByRole('button', { name: new RegExp('^' + field + ',') }).click()
    await page.getByRole('menuitem', { name: option, exact: true }).click()
  })
async function open(page: Page, path: string, range: Range = 'Last 24 hours') {
  await page.goto(path)
  await expect(page.locator('.plot svg')).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  if (range !== 'Last 24 hours') await choose(page, 'Time range', range)
}

const markers = (page: Page) => page.locator('.plot svg path[transform^="matrix"]')
/** Marker centres, taken before any hover because hovering reorders the drawing. */
const centres = (page: Page) =>
  markers(page).evaluateAll((paths) =>
    paths.map((path) => {
      const { x, y, width, height } = path.getBoundingClientRect()
      return { x: x + width / 2, y: y + height / 2 }
    }),
  )
const lines = (page: Page) =>
  page
    .locator('.readout')
    .evaluate((box) =>
      [...box.children].map(
        (line) =>
          [...line.querySelectorAll('span, b')].map((part) => part.textContent).join(' ') ||
          line.textContent!,
      ),
    )
/** Point at the chart and read its tooltip, once any earlier tooltip has gone. */
async function read(page: Page, { x, y }: { x: number; y: number }) {
  const box = page.locator('.readout')
  await page.mouse.move(0, 0)
  await expect(box).toBeHidden()
  await page.mouse.move(x, y)
  await expect(box).toBeVisible()
  return lines(page)
}

async function table(page: Page) {
  await page.getByLabel('Table view').click()
  const rows = await page
    .locator('tbody tr')
    .evaluateAll((all) =>
      all.map((row) => [...row.querySelectorAll('td')].map((cell) => cell.textContent!)),
    )
  await page.getByLabel('Chart view').click()
  await expect(page.locator('.plot svg')).toBeVisible()
  return rows
}
const amount = (text: string) => Number(text.replace('−', '-').replace(/[^\d.-]/g, ''))
function agrees([interval, now, before, gap, ...alerts]: string[], row: string[]) {
  expect(interval).toBe(row[0])
  // One decimal in the tooltip and two in the table: 281.849 kWh reads 281.8 and 281.85.
  for (const [i, reading] of [now, before, gap].entries())
    expect(Math.abs(amount(reading) - amount(row[i + 1])), interval + ' ' + reading).toBeLessThan(
      0.056,
    )
  expect(alerts.map((alert) => alert.replace(/(.*) (\w+)$/, '$2 $1')).join(', ') || '—').toBe(
    row[4],
  )
}

/** Hover every rendered marker, then hold each tooltip against the table. */
async function verify(page: Page, expected: string[][]) {
  await expect(markers(page)).toHaveCount(expected.length)
  const seen: string[][] = []
  for (const centre of await centres(page)) seen.push(await read(page, centre))
  expect(seen).toEqual(expected)
  const rows = await table(page)
  for (const tooltip of seen)
    agrees(
      tooltip,
      rows.find(([interval]) => interval === tooltip[0])!,
    )
}

/** Centre of a chart label, used to find the height of each lane. */
async function labelled(page: Page, text: string) {
  const label = page.locator('.plot svg').getByText(text, { exact: true })
  const box = (await label.boundingBox())!
  return box.y + box.height / 2
}
/** Run the pointer along one lane and hold every interval against the table. */
async function sweep(page: Page, y: number, rows: string[][]) {
  const plot = (await page.locator('.plot').boundingBox())!
  const band = (plot.width - 62) / rows.length // 50px of scale and a 12px margin
  for (const [i, row] of rows.entries()) {
    await page.mouse.move(plot.x + 50 + (i + 0.5) * band, y)
    await expect(page.locator('.readout strong')).toHaveText(row[0])
    agrees(await lines(page), row)
  }
}

/** Add code to one Vite demo module, in this browser only. */
const extend = (page: Page, module: string, code: string) =>
  page.route(`**/${module}*`, async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, body: (await response.text()) + '\n' + code })
  })
const readings = (page: Page, change: string) =>
  extend(
    page,
    'demo/service.ts',
    `const original = demoService.overview
    const change = ${change}
    demoService.overview = async scope => change(await original(scope))`,
  )

for (const [name, path] of Object.entries(pages))
  for (const range of ranges)
    test(`${name}, ${range.toLowerCase()}: alert markers show their own interval`, async ({
      page,
    }) => {
      await open(page, path, range)
      await verify(page, main[range])
    })

test('alerts in one interval are listed together, from any of their markers', async ({ page }) => {
  await open(page, '/', 'Last 7 days')
  // Two Engineering Block alerts share a day, so they share one counted marker.
  await expect(page.locator('.plot svg').getByText('2', { exact: true })).toBeVisible()
  const [, ...today] = await centres(page)
  const tooltips = []
  for (const centre of today) tooltips.push(await read(page, centre))
  expect(new Set(today.map(({ x }) => Math.round(x))).size).toBe(1)
  expect(tooltips).toHaveLength(3)
  for (const tooltip of tooltips) expect(tooltip.slice(4)).toEqual([spike, cooling, standby, meter])
  // The energy lane above them describes the same interval.
  const energy = (await labelled(page, 'Energy, kWh')) + 60
  expect(await read(page, { x: today[0].x, y: energy })).toEqual(tooltips[0])
})

test('Overview filters keep each marker on its own interval', async ({ page }) => {
  await open(page, '/')
  await redraw(page, () => page.locator('.rank').filter({ hasText: 'Engineering Block' }).click())
  await verify(page, [
    tip('18:00', '116.3', '84.7', '+31.5', standby),
    tip('23:00', '52.6', '52.0', '+0.6', spike),
  ])
  await choose(page, 'Building', 'Science Centre')
  await verify(page, [tip('21:00', '32.7', '27.6', '+5.1', meter)])
  await choose(page, 'Campus', 'North Campus')
  await verify(page, [tip('22:00', '117.3', '108.3', '+9.1', 'High cooling demand RC')])
  await choose(page, 'Time range', 'Last 7 days')
  await verify(page, [
    tip('15 Dec', '3,328.7', '4,041.7', '−713.0', 'Lighting schedule restored LH'),
    tip('16 Dec', '3,847.6', '3,345.9', '+501.7', 'High cooling demand RC'),
  ])
})

test('Digital Twin selections keep each marker on its own interval', async ({ page }) => {
  await open(page, '/digital-twin', 'Last 30 days')
  const select = (name: string) =>
    redraw(page, () => page.locator('.leaf').filter({ hasText: name }).click())
  await select('Administration')
  await verify(page, [tip('15 Dec', '506.6', '476.8', '+29.8', settled)])
  await select('Lecture Hall')
  await verify(page, [tip('15 Dec', '379.1', '357.7', '+21.3', 'Lighting schedule restored LH')])
  await choose(page, 'Building', 'All buildings')
  await verify(page, [
    tip('15 Dec', '3,328.7', '3,157.1', '+171.6', 'Lighting schedule restored LH'),
    tip('16 Dec', '3,847.6', '3,093.8', '+753.8', 'High cooling demand RC'),
  ])
})

test('every other part of the chart keeps the readings of its own interval', async ({ page }) => {
  await open(page, '/')
  const hours = await table(page)
  expect(hours).toHaveLength(24)
  const energy = await labelled(page, 'Energy, kWh')
  const difference = await labelled(page, 'Difference, kWh')
  const alerts = await labelled(page, 'Alerts by building')
  await sweep(page, (energy + difference) / 2, hours)
  await sweep(page, (difference + alerts) / 2, hours)
  await sweep(page, await labelled(page, 'AD'), hours)

  await open(page, '/digital-twin', 'Last 30 days')
  const days = await table(page)
  expect(days).toHaveLength(30)
  await sweep(page, (await labelled(page, 'Energy, kWh')) + 40, days)
  await sweep(page, await labelled(page, 'AD'), days)
})

test('holding an open alert leaves its tooltip unchanged', async ({ page }) => {
  await open(page, '/')
  await page.locator('.queue').getByText('High standby load').click()
  await expect(page.locator('.plot svg path[fill^="color-mix"]')).toHaveCount(3)
  const [marker] = await centres(page)
  expect(await read(page, marker)).toEqual(main['Last 24 hours'][0])
  const energy = (await labelled(page, 'Energy, kWh')) + 60
  expect(await read(page, { x: marker.x, y: energy })).toEqual(main['Last 24 hours'][0])
})

test('an alert without a usable time stays in the list and off the chart', async ({ page }) => {
  await readings(
    page,
    `data => ({
      ...data,
      alerts: [
        ...data.alerts,
        ...[400, -3, NaN, null, undefined].map((ageHours, i) => ({
          ...data.alerts[0], id: 'unplaced-' + i, title: 'Unplaced ' + i, ageHours,
        })),
      ],
    })`,
  )
  await open(page, '/')
  await verify(page, main['Last 24 hours'])
  expect((await table(page)).flat().join()).not.toContain('Unplaced')
  await expect(page.locator('.queue').getByText(/^Unplaced \d$/)).toHaveCount(5)
  await expect(page.locator('.queue').getByText('time unknown')).toHaveCount(3)
})

test('a missing interval leaves alerts unplaced instead of on a neighbour', async ({ page }) => {
  await readings(
    page,
    `data => ({ ...data, series: data.series.filter(({ label }) => label !== '20:00') })`,
  )
  await open(page, '/')
  const rows = await table(page)
  expect(rows).toHaveLength(23)
  expect(rows.map((row) => row[4])).toEqual(rows.map(() => '—'))
  await expect(markers(page)).toHaveCount(0)
  await sweep(page, (await labelled(page, 'Energy, kWh')) + 60, rows)
  await sweep(page, await labelled(page, 'EB'), rows)
  await expect(page.locator('.queue details')).toHaveCount(4)
})

test('a mark that names no interval shows no tooltip', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await extend(
    page,
    'dashboard/analysis.ts',
    `const resolve = intervalOf
    intervalOf = (marks, rows) => resolve(marks.map(() => ({ value: [99, 0] })), rows)`,
  )
  await open(page, '/')
  const shapes = page.locator('.plot svg path')
  const [marker] = await centres(page)
  const idle = await shapes.count()
  await page.mouse.move(marker.x, marker.y)
  // The shading proves that the chart saw the pointer before the tooltip is judged.
  await expect.poll(() => shapes.count()).toBeGreaterThan(idle)
  await expect(page.locator('.readout')).toHaveCount(0)
  expect(errors).toEqual([])
})

test('marks resolve only to one interval that exists and that they all share', () => {
  const rows = intervals(overview({ campus: 'main', building: 'all', period: '24h' }), '24h')
  const at = (...places: unknown[]) =>
    intervalOf(
      places.map((place) => ({ value: [place, 1] })),
      rows,
    )
  expect(at(0)).toBe(rows[0])
  expect(at(18)).toBe(rows[18])
  expect(at(23, 23, 23)).toBe(rows[23])
  for (const places of [[], [24], [-1], [1.5], [NaN], ['18'], ['18:00'], [null], [18, 21]])
    expect(at(...places), JSON.stringify(places)).toBeUndefined()
  expect(intervalOf([{}], rows)).toBeUndefined()
  expect(intervalOf([{ value: 18 }], rows)).toBeUndefined()
})
