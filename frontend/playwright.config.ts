import { defineConfig } from '@playwright/test'
const baseURL = 'http://127.0.0.1:5187'
export default defineConfig({
  testDir: 'tests',
  workers: 1,
  use: { baseURL, channel: 'chrome', viewport: { width: 1440, height: 960 } },
  webServer: { command: 'npm run dev -- --port 5187 --strictPort', url: baseURL },
})
