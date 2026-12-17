import { expect, test, type Page } from '@playwright/test'
import type { Scope } from '../src/api/contracts'
import { overview } from '../src/demo/service'

// Intercept only the Vite demo module. Keep the real app, query cache and focus
// manager, but let each test release individual requests in any order.
async function controlled(page: Page) {
  const calls: { scope: Scope; resolve: (ok: boolean) => void }[] = []
  await page.exposeFunction(
    'waitForReading',
    (scope: Scope) => new Promise<boolean>((resolve) => calls.push({ scope, resolve })),
  )
  await page.route('**/demo/service.ts*', async (route) => {
    const response = await route.fetch()
    await route.fulfill({
      response,
      body:
        (await response.text()) +
        `
      const original = demoService.overview
      demoService.overview = async scope => {
        if (!await window.waitForReading(scope)) throw new Error('Synthetic failure')
        return original(scope)
      }
    `,
    })
  })
  await page.clock.setFixedTime(new Date('2026-12-16T00:00:00Z'))
  await page.goto('/')
  const csv = page.getByRole('button', { name: 'Export CSV' })
  const table = page.getByRole('button', { name: 'Table view' })
  async function request(index: number) {
    await expect.poll(() => calls.length).toBeGreaterThan(index)
    return calls[index]
  }
  await expect(csv).toBeDisabled()
  ;(await request(0)).resolve(true)
  await expect(csv).toBeEnabled()
  return { csv, table, request }
}

async function choose(page: Page, label: string, option: string) {
  const trigger = page.getByRole('button', { name: new RegExp('^' + label + ',') })
  await trigger.press('Enter')
  await page.getByRole('menuitem', { name: option, exact: true }).press('Enter')
  await expect(trigger).toBeFocused()
  return trigger
}

async function refocus(page: Page) {
  // Query v5's browser focus manager listens to visibilitychange.
  await page.clock.setFixedTime(new Date('2026-12-16T00:01:01Z'))
  await page.evaluate(() => {
    Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' })
    document.dispatchEvent(new Event('visibilitychange', { bubbles: true }))
    Reflect.deleteProperty(document, 'visibilityState')
    document.dispatchEvent(new Event('visibilitychange', { bubbles: true }))
  })
}

test('time range retains table and focus, blanking unmatched values and gating CSV', async ({
  page,
}) => {
  const { csv, table, request } = await controlled(page)
  await table.click()
  const range = await choose(page, 'Time range', 'Last 7 days')
  const next = await request(1)
  await expect(page.getByRole('status')).toContainText('Loading selected')
  await expect(table).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('tbody tr')).toHaveCount(0)
  await expect(csv).toBeDisabled()
  next.resolve(true)
  await expect(page.locator('tbody tr')).toHaveCount(7)
  await expect(range).toBeFocused()
  await expect(csv).toBeEnabled()
})

test('keyboard selection preserves map, ranked row and dropdown focus', async ({ page }) => {
  const { request, csv } = await controlled(page)
  const block = page.locator('.map').getByRole('button', { name: 'Engineering Block', exact: true })
  await block.press('Enter')
  const first = await request(1)
  await expect(block).toBeFocused()
  first.resolve(true)
  await expect(csv).toBeEnabled()
  await expect(block).toBeFocused()
  await block.press('Space')
  await expect(block).toHaveAttribute('aria-pressed', 'false')
  const row = page.locator('.rank').filter({ hasText: 'Central Library' })
  await row.press('Enter')
  const second = await request(2)
  await expect(row).toBeFocused()
  second.resolve(true)
  await expect(csv).toBeEnabled()
  await expect(row).toBeFocused()
  await page.getByText('Show all').press('Enter')
  await expect(row).toBeFocused()
  const building = await choose(page, 'Building', 'Science Centre')
  ;(await request(3)).resolve(true)
  await expect(csv).toBeEnabled()
  await expect(building).toBeFocused()
  await page.getByText('Reset').press('Enter')
  await expect(page.locator('.map').getByLabel('Science Centre')).toBeFocused()
})

test('stale window refocus refreshes in place with the same focused table control', async ({
  page,
}) => {
  const { table, csv, request } = await controlled(page)
  await table.click()
  const original = await table.elementHandle()
  await refocus(page)
  const refresh = await request(1)
  await expect(page.getByRole('status')).toContainText('Updating readings')
  await expect(page.locator('tbody tr')).toHaveCount(24)
  await expect(table).toBeFocused()
  await expect(csv).toBeDisabled()
  const downloads: string[] = []
  page.on('download', (file) => downloads.push(file.suggestedFilename()))
  await csv.dispatchEvent('click')
  refresh.resolve(true)
  await expect(csv).toBeEnabled()
  expect(downloads).toEqual([])
  expect(await original?.evaluate((node) => node === document.activeElement)).toBe(true)
  await expect(table).toHaveAttribute('aria-pressed', 'true')
})

test('late response cannot replace a newer filter result', async ({ page }) => {
  const { table, request, csv } = await controlled(page)
  await table.click()
  await choose(page, 'Time range', 'Last 7 days')
  const slow = await request(1)
  await choose(page, 'Time range', 'Last 30 days')
  const latest = await request(2)
  expect(latest.scope.period).toBe('30d')
  latest.resolve(true)
  await expect(page.locator('tbody tr')).toHaveCount(30)
  slow.resolve(true)
  // A round trip through the cache also proves the older response settled.
  await choose(page, 'Time range', 'Last 7 days')
  await expect(page.locator('tbody tr')).toHaveCount(7)
  await choose(page, 'Time range', 'Last 30 days')
  await expect(page.locator('tbody tr')).toHaveCount(30)
  await expect(csv).toBeEnabled()
})

test('campus switch hides previous snapshot through failure and retry', async ({ page }) => {
  const { csv, request } = await controlled(page)
  await expect(page.locator('.plot svg')).toBeVisible()
  await choose(page, 'Campus', 'North Campus')
  const next = await request(1)
  expect(next.scope.campus).toBe('north')
  await expect(page.getByText('Engineering Block')).toHaveCount(0)
  await expect(page.getByText('Unusual power spike')).toHaveCount(0)
  await expect(page.locator('.plot svg')).toHaveCount(0)
  await expect(page.locator('.metric strong').first()).toHaveText('—')
  await expect(csv).toBeDisabled()
  next.resolve(false)
  await expect(page.getByRole('alert')).toContainText('Unable to load')
  await expect(csv).toBeDisabled()
  await page.getByText('Try again').click()
  const retry = await request(2)
  expect(retry.scope).toEqual(next.scope)
  retry.resolve(true)
  await expect(csv).toBeEnabled()
  await expect(page.locator('.kWh strong')).toContainText(
    Math.round(overview(next.scope).current.kWh).toLocaleString('en-IN'),
  )
})

test('refetch failure labels cached readings until successful retry', async ({ page }) => {
  const { table, csv, request } = await controlled(page)
  await table.click()
  await refocus(page)
  ;(await request(1)).resolve(false)
  await expect(page.getByRole('alert')).toContainText('last successful')
  await expect(page.locator('tbody tr')).toHaveCount(24)
  await expect(csv).toBeDisabled()
  await page.getByText('Try again').click()
  const retry = await request(2)
  await expect(csv).toBeDisabled()
  retry.resolve(true)
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(csv).toBeEnabled()
  await expect(page.locator('tbody tr')).toHaveCount(24)
})
