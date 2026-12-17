import { test, expect, type Page } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { overview } from '../src/demo/service'
import { campuses } from '../src/demo/fixtures'
import { routes } from '../src/app/routes'

test('energy totals reconcile across buildings, periods and tariff', () => {
  for (const campus of campuses)
    for (const period of ['24h', '7d', '30d'] as const) {
      const data = overview({ campus: campus.id, building: 'all', period })
      const total = campus.buildings.reduce(
        (sum, b) => sum + overview({ campus: campus.id, building: b.id, period }).current.kWh,
        0,
      )
      expect(data.current.kWh).toBeCloseTo(total, 6)
      expect(data.current.cost).toBeCloseTo(total * 8.5)
      expect(data.current.anomalies).toBe(data.alerts.filter((a) => a.active).length)
      expect(data.series.length).toBe(period === '24h' ? 24 : parseInt(period))
    }
})
async function choose(page: Page, selector: RegExp, name: string) {
  await page.getByRole('button', { name: selector }).click()
  await page.getByRole('menuitem', { name, exact: true }).click()
}
test('filters, table and exported CSV agree', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('.plot svg')).toBeVisible()
  const demand = await page.locator('.kW strong').innerText()
  await choose(page, /^Time range/, 'Last 7 days')
  await expect(page.locator('.kW strong')).toHaveText(demand)
  await choose(page, /^Building,/, 'Central Library')
  await page.getByRole('button', { name: 'Table view' }).click()
  await expect(page.locator('tbody tr')).toHaveCount(7)
  const download = page.waitForEvent('download')
  await page.getByText('Export CSV').click()
  const csv = await readFile(await (await download).path(), 'utf8')
  const rows = csv.split('\r\n').slice(1)
  expect(rows).toHaveLength(7)
  expect(rows[0]).toContain('"synthetic","Main Campus","Central Library"')
  const sum = rows.reduce((total, row) => total + Number(row.split('"')[13]), 0)
  expect(Math.round(sum).toLocaleString('en-IN')).toBe(
    (await page.locator('.kWh strong').innerText()).split(' ')[0],
  )
  await choose(page, /^Campus,/, 'North Campus')
  await expect(page.getByRole('button', { name: 'Building, All buildings' })).toBeVisible()
  await choose(page, /^Building,/, 'Design Studio')
  await expect(page.getByText('No alerts in this time range.')).toBeVisible()
})
test('campus preview filters by keyboard, alerts expand and read status updates', async ({
  page,
}) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Engineering Block', exact: true }).press('Enter')
  await expect(page.locator('.anomalies strong')).toHaveText('2')
  await page.getByText('View all').click()
  const panel = page.getByRole('dialog')
  await panel.getByText('Unusual power spike').click()
  await expect(panel.getByText(/lab circuit/)).toBeVisible()
  await panel.getByText('Mark all read').click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Notifications, 0 unread' })).toBeVisible()
  await page.getByLabel('Expand campus preview').click()
  await page.getByText('Reset').click()
  await expect(page.getByText('4 buildings')).toBeVisible()
  await page.locator('.rank').last().click()
  await page.getByText('Energy overview').click()
  await expect(page.getByText('No alerts in this time range.')).toBeVisible()
})
test('preferences persist and placeholder routes clearly identify scope', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Collapse sidebar').click()
  await page.getByLabel('Switch to dark theme').click()
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.getByLabel('Expand sidebar').click()
  for (const route of routes.slice(2, -1)) {
    await page.getByRole('link', { name: route.name, exact: true }).click()
    await expect(page.getByText(route.name + ' is planned')).toBeVisible()
  }
  await page.getByLabel('User profile').click()
  await page.getByRole('menuitem', { name: 'Settings' }).click()
  await expect(page.getByText('Appearance')).toBeVisible()
})
test('table remains usable when the chart module cannot load', async ({ page }) => {
  await page.route('**/charts/plot.ts*', (route) => route.abort())
  await page.goto('/')
  await expect(page.getByRole('alert')).toContainText('Chart unavailable')
  await page.getByLabel('Table view').click()
  await expect(page.locator('tbody tr')).toHaveCount(24)
})
test('mobile navigation and responsive layout', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('.plot svg')).toBeVisible()
  for (const width of [1131, 901, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
  }
  await page.getByLabel('Open navigation').click()
  await page.getByRole('link', { name: 'Forecasting' }).click()
  await expect(page.getByText('Forecasting is planned')).toBeVisible()
  await expect(page.getByRole('dialog')).toHaveCount(0)
})
