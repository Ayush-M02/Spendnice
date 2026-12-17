import { defineConfig, devices } from '@playwright/test';

const isCi = process.env.CI !== undefined;

/** Runs against a stack that is already up: `make dev`, then `make e2e`. */
export default defineConfig({
  testDir: './tests',
  forbidOnly: isCi,
  retries: isCi ? 1 : 0,
  reporter: isCi ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8080',
    trace: 'on-first-retry',
  },
  projects: [
    { name: 'setup', testMatch: /\.setup\.ts$/ },
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'] },
      dependencies: ['setup'],
    },
    {
      name: 'phone',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 360, height: 740 },
      },
      dependencies: ['setup'],
    },
  ],
});
