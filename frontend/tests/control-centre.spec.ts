import { expect, test, type Page } from '@playwright/test'
import type { Alert, Scope } from '../src/api/contracts'
import { finding, intervals } from '../src/dashboard/analysis'
import { campuses } from '../src/demo/fixtures'
import { overview } from '../src/demo/service'
import { sitePlan } from '../src/demo/sitePlans'
import { plateCodes, raisedAt } from '../src/shared/format'
import { paintOrder, type Volume } from '../src/twin/projection'

const main: Scope = { campus: 'main', building: 'all', period: '24h' }
const kWh = (scope: Scope) => Math.round(overview(scope).current.kWh).toLocaleString('en-IN')

/** Append to the Vite demo module only. Nothing else about the app changes. */
const extendService = (page: Page, code: string) =>
  page.route('**/demo/service.ts*', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, body: (await response.text()) + '\n' + code })
  })

/** Hold every reading until the test releases it. */
async function controlled(page: Page, path: string) {
  const calls: { scope: Scope; resolve: (ok: boolean) => void }[] = []
  await page.exposeFunction(
    'waitForReading',
    (scope: Scope) => new Promise<boolean>((resolve) => calls.push({ scope, resolve })),
  )
  await extendService(
    page,
    `const original = demoService.overview
    demoService.overview = async scope => {
      if (!await window.waitForReading(scope)) throw new Error('Synthetic failure')
      return original(scope)
    }`,
  )
  await page.clock.setFixedTime(new Date('2026-12-16T00:00:00Z'))
  await page.goto(path)
  const request = async (index: number) => {
    await expect.poll(() => calls.length).toBeGreaterThan(index)
    return calls[index]
  }
  ;(await request(0)).resolve(true)
  await expect(page.getByRole('status')).toContainText('16 Dec 2026')
  return request
}
const block = (page: Page, name: string) =>
  page.locator('.map').getByRole('button', { name, exact: true })

test('workspace stays mounted and focused while a building loads, without old readings', async ({
  page,
}) => {
  const request = await controlled(page, '/digital-twin')
  const inspector = page.locator('.inspector')
  await expect(inspector).toContainText(kWh(main) + ' kWh')
  const library = block(page, 'Central Library')
  await library.press('Enter')
  const next = await request(1)
  expect(next.scope.building).toBe('b')
  await expect(library).toBeFocused()
  await expect(library).toHaveAttribute('aria-pressed', 'true')
  await expect(inspector).toContainText('Readings for this selection have not loaded')
  await expect(inspector).not.toContainText(kWh(main))
  await expect(page.locator('.plot svg')).toHaveCount(0)
  // Campus-wide comparison is its own reading, so it stays available and truthful.
  await expect(page.locator('.rank')).toHaveCount(4)
  await expect(page.locator('.branch').first()).toContainText(kWh(main))
  next.resolve(true)
  await expect(inspector).toContainText(kWh({ ...main, building: 'b' }) + ' kWh')
  await expect(inspector).toContainText('28%')
  await expect(library).toBeFocused()

  // Grey buildings mean nothing is open only once alerts load, so the drawing says which.
  const status = page.locator('.map-status')
  await expect(status).toContainText('Central Library, 1 open')
  await page.locator('.branch').filter({ hasText: 'North Campus' }).click()
  await expect(status).toContainText('4 buildings, alerts not loaded')
  ;(await request(2)).resolve(true)
  await expect(status).toContainText('4 buildings, 1 with open alerts')
})

test('drawing controls change the view, pan without selecting, and return to the full campus', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/digital-twin')
  const roof = page.locator('.block .roof').first()
  const [zoomIn, zoomOut] = [page.getByLabel('Zoom in'), page.getByLabel('Zoom out')]
  const status = page.locator('.map-status')
  const needle = page.locator('.north path')
  await expect(needle).toHaveCSS('rotate', '30deg')
  const start = await roof.getAttribute('d')
  await page.getByRole('button', { name: 'Energy share' }).click()
  await expect(status).toContainText('12% to 39% of campus use')
  await page.getByLabel('Turn right').click()
  await expect(needle).toHaveCSS('rotate', '120deg')
  await page.getByLabel('Turn left').click()
  await page.getByRole('button', { name: 'Plan', exact: true }).click()
  await expect(needle).toHaveCSS('rotate', '0deg')
  await page.getByRole('button', { name: 'Angled' }).click()
  await expect(roof).toHaveAttribute('d', start!)

  // At its limit a control stays focusable, so keyboard users keep their place.
  await expect(zoomOut).toHaveAttribute('aria-disabled', 'true')
  for (let i = 0; i < 4; i++) await zoomIn.press('Enter')
  await expect(zoomIn).toHaveAttribute('aria-disabled', 'true')
  await expect(zoomIn).toBeFocused()
  const zoomed = await roof.getAttribute('d')
  const map = (await page.locator('.map').boundingBox())!
  await page.mouse.move(map.x + map.width / 2, map.y + map.height / 2)
  await page.mouse.down()
  await page.mouse.move(map.x + map.width / 2 - 60, map.y + map.height / 2 - 30, { steps: 4 })
  await page.mouse.up()
  await expect(roof).not.toHaveAttribute('d', zoomed!)
  await expect(page.locator('.block[aria-pressed="true"]')).toHaveCount(0)
  await page.getByLabel('Fit campus').click()
  await expect(roof).toHaveAttribute('d', start!)
  await expect(zoomOut).toHaveAttribute('aria-disabled', 'true')
})

test('load bus keeps every building for direct switching', async ({ page }) => {
  await page.goto('/')
  const feeders = page.locator('.rank')
  await feeders.filter({ hasText: 'Engineering Block' }).click()
  await expect(page.locator('.kWh strong')).toContainText(kWh({ ...main, building: 'a' }))
  await expect(feeders).toHaveCount(4)
  await feeders.filter({ hasText: 'Science Centre' }).click()
  await expect(page.locator('.kWh strong')).toContainText(kWh({ ...main, building: 'c' }))
  await expect(page.locator('.rank[aria-pressed="true"]')).toContainText('21%')
})

test('an open alert holds its interval on every timeline lane', async ({ page }) => {
  await page.goto('/')
  const held = page.locator('.plot svg path[fill^="color-mix"]')
  const open = page.locator('.queue details[open]')
  const alert = page.locator('.queue').getByText('High standby load')
  await expect(page.locator('.plot svg')).toBeVisible()
  await expect(held).toHaveCount(0)
  await page.locator('.queue').getByText('Unusual power spike').click()
  await alert.click()
  await expect(open).toHaveCount(1)
  await expect(held).toHaveCount(3)

  // The shortcut disappears with its own selection, so focus moves to the feeder it chose.
  await open.getByText('Show only Engineering Block').press('Enter')
  await expect(page.locator('#feeder-a')).toBeFocused()
  await expect(page.locator('#feeder-a')).toHaveAttribute('aria-pressed', 'true')

  // The open row and the held interval stay in step through other selections and back.
  await page.locator('#feeder-d').click()
  await expect(page.getByText('No alerts in this time range.')).toBeVisible()
  await expect(held).toHaveCount(0)
  await page.getByText('Show all').click()
  await expect(open).toContainText('High standby load')
  await expect(held).toHaveCount(3)
  await alert.click()
  await expect(open).toHaveCount(0)
  await expect(held).toHaveCount(0)
})

test('a failed campus comparison is stated without blocking current readings', async ({ page }) => {
  const request = await controlled(page, '/')
  await page.locator('.rank').first().click()
  ;(await request(1)).resolve(true)
  const csv = page.getByRole('button', { name: 'Export CSV' })
  await expect(csv).toBeEnabled()
  await page.clock.setFixedTime(new Date('2026-12-16T00:01:01Z'))
  await page.evaluate(() =>
    document.dispatchEvent(new Event('visibilitychange', { bubbles: true })),
  )
  const refreshed = [await request(2), await request(3)]
  expect(refreshed.map(({ scope }) => scope.building).sort()).toEqual(['a', 'all'])
  for (const { scope, resolve } of refreshed) resolve(scope.building !== 'all')
  await expect(page.getByRole('alert')).toContainText('Unable to refresh the campus comparison')
  await expect(csv).toBeEnabled()
  await page.getByText('Try again').click()
  const retry = await request(4)
  expect(retry.scope.building).toBe('all')
  retry.resolve(true)
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('a failed campus list never looks like loading, and recovers on retry', async ({ page }) => {
  await extendService(
    page,
    `const list = demoService.campuses
    let failed = false
    demoService.campuses = async () => {
      if (failed) return list()
      failed = true
      throw new Error('Synthetic failure')
    }`,
  )
  await page.goto('/digital-twin')
  await expect(page.getByRole('alert')).toContainText('Unable to load campuses')
  await expect(page.getByRole('status')).toHaveText('No readings')
  await page.getByText('Try again').click()
  await expect(page.locator('.rank')).toHaveCount(4)
  await expect(page.getByRole('status')).toContainText('16 Dec 2026')
})

test('workspace fits every supported width', async ({ page }) => {
  await page.goto('/digital-twin')
  await expect(page.locator('.plot svg')).toBeVisible()
  for (const width of [1280, 1131, 901, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
  }
})

test('derived context only restates service readings', () => {
  for (const period of ['24h', '7d', '30d'] as const) {
    const data = overview({ ...main, period })
    const rows = intervals(data, period)
    expect(rows).toHaveLength(data.series.length)
    expect(rows.flatMap((row) => row.alerts)).toHaveLength(data.alerts.length)
    const above = data.series.filter((s) => s.current > s.previous).length
    expect(finding(rows, period)).toContain(`in ${above} of ${rows.length}`)
  }
  const day = intervals(overview(main), '24h')
  const titles = (label: string) =>
    day.find((row) => row.label === label)!.alerts.map((alert: Alert) => alert.title)
  expect(titles('18:00')).toEqual(['High standby load'])
  expect(titles('23:00')).toEqual(['Unusual power spike', 'HVAC running after hours'])
  expect(raisedAt('16 Dec 2026 · 23:59 IST', 5)).toBe('18:59')
  expect(raisedAt('16 Dec 2026 · 23:59 IST', 30)).toBe('15 Dec, 17:59')
  expect(raisedAt('a minute ago', 5)).toBe('5 h before snapshot')
})

test('plates and drawings cope with any campus the service returns', () => {
  const named = (...names: string[]) => names.map((name) => ({ id: name, name }))
  expect(Object.values(plateCodes(named('Science Centre', 'Student Centre', 'Gym')))).toEqual([
    'SC1',
    'SC2',
    'GY',
  ])
  const extra = { ...campuses[0], buildings: [...campuses[0].buildings, ...named('New Hostel')] }
  const fewer = { ...campuses[0], buildings: campuses[0].buildings.slice(1) }
  for (const campus of [...campuses, extra, fewer, { id: 'x', name: 'X', buildings: [] }])
    expect(Object.keys(sitePlan(campus).buildings).sort()).toEqual(
      campus.buildings.map(({ id }) => id).sort(),
    )
  // Seen from the south, the northern box is painted first; from the north, last.
  const north: Volume = { x: 0, y: 0, w: 10, d: 10, floors: 1 }
  const south: Volume = { x: 0, y: 20, w: 10, d: 10, floors: 1 }
  expect(paintOrder([south, north], (v) => v, 30)).toEqual([north, south])
  expect(paintOrder([south, north], (v) => v, 210)).toEqual([south, north])
})
