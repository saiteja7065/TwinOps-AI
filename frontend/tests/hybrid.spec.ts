import { expect, test, type Page } from '@playwright/test'

async function framed(page: Page, name: string) {
  const map = page.locator('.map')
  const block = map.locator('.block.selected')
  await expect(block).toHaveAttribute('aria-label', name)
  await expect(page.locator('.inspector h2')).toHaveText(name)
  await expect
    .poll(async () => {
      const mapRect = (await map.boundingBox())!
      const shapes = await block
        .locator('.roof,.wall')
        .evaluateAll((nodes) => nodes.map((n) => n.getBoundingClientRect().toJSON()))
      const label = (await map.locator('.marker.selected').boundingBox())!
      return (
        shapes.length > 0 &&
        [...shapes, label].every(
          (r) =>
            r.x >= mapRect.x &&
            r.x + r.width <= mapRect.x + mapRect.width &&
            r.y >= mapRect.y + 40 &&
            r.y + r.height <= mapRect.y + mapRect.height - 26,
        )
      )
    })
    .toBe(true)
}

for (const pose of ['Angled', 'Plan']) {
  test('zoomed ' + pose + ' drawing follows explorer and header after a pan', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/digital-twin')
    await page.getByRole('button', { name: pose, exact: true }).click()
    const leaves = page.locator('.leaf')
    await leaves.first().click()
    await page.getByLabel('Turn right').click()
    for (let i = 0; i < 3; i++) await page.getByLabel('Zoom in').click()
    const frame = (await page.locator('.map').boundingBox())!
    const x = frame.x + frame.width / 2,
      y = frame.y + frame.height / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x + 135, y + 100, { steps: 5 })
    await page.mouse.up()
    const admin = leaves.filter({ hasText: 'Administration' })
    await admin.press('Enter')
    await framed(page, 'Administration')
    await expect(admin).toBeFocused()
    await expect(page.getByLabel('Zoom out')).toHaveAttribute('aria-disabled', 'false')
    await page.getByRole('button', { name: /^Building,/ }).click()
    await page.getByRole('menuitem', { name: 'Central Library' }).click()
    await framed(page, 'Central Library')
    await expect(page.getByRole('button', { name: pose, exact: true })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await expect(page.locator('.north path')).toHaveCSS(
      'rotate',
      pose === 'Plan' ? '90deg' : '120deg',
    )
  })
}

// Hold the retry so we can exercise user navigation independently of network timing.
async function failOnce(page: Page, method: 'overview' | 'campuses', path: string) {
  let release!: () => void
  const resume = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.exposeFunction('resumeRequest', () => resume)
  await page.route('**/demo/service.ts*', async (route) => {
    const response = await route.fetch()
    await route.fulfill({
      response,
      body:
        (await response.text()) +
        `
      const read=demoService.${method}
      let attempt=0
      demoService.${method}=async (...args)=>{
        if(++attempt===1) throw Error('Synthetic failure')
        await window.resumeRequest()
        return read(...args)
      }
    `,
    })
  })
  await page.goto(path)
  await page.getByRole('button', { name: 'Try again' }).press('Enter')
  await expect(page.getByRole('status')).toContainText('Loading')
  return release
}
test('retry focuses the energy summary', async ({ page }) => {
  const release = await failOnce(page, 'overview', '/')
  release()
  await expect(page.getByRole('region', { name: 'Energy summary' })).toBeFocused()
})
test('campus list retry waits for the inspector readings', async ({ page }) => {
  const release = await failOnce(page, 'campuses', '/digital-twin')
  release()
  await expect(page.locator('.inspector')).toBeFocused()
  await expect(page.locator('.inspector')).toContainText('Total consumption')
})
test('a delayed retry respects focus moved by the user', async ({ page }) => {
  const release = await failOnce(page, 'overview', '/')
  const toggle = page.getByRole('button', { name: 'Switch to dark theme' })
  await toggle.focus()
  release()
  await expect(page.locator('.plot svg')).toBeVisible()
  await expect(toggle).toBeFocused()
})
test('a comparison retry returns focus to the building comparison', async ({ page }) => {
  await page.route('**/demo/service.ts*', async (route) => {
    const response = await route.fetch()
    await route.fulfill({
      response,
      body:
        (await response.text()) +
        `
      const read=demoService.overview
      let failed=false
      demoService.overview=async scope=>{
        if(scope.building==='all' && scope.period==='7d' && !failed){
          failed=true
          throw Error('Synthetic failure')
        }
        return read(scope)
      }
    `,
    })
  })
  await page.goto('/')
  await page.locator('#feeder-a').click()
  await page.getByRole('button', { name: /^Time range,/ }).click()
  await page.getByRole('menuitem', { name: 'Last 7 days' }).click()
  await page.getByRole('button', { name: 'Try again' }).press('Enter')
  await expect(page.locator('.bus')).toBeFocused()
  await expect(page.locator('#feeder-a')).toContainText('39%')
})
