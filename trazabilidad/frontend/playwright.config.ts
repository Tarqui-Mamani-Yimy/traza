import { defineConfig, devices } from '@playwright/test';

/**
 * E2E tests for CU-040 / CU-041.
 * Prerequisites: backend on :8000, `ng serve` on :4200 (or E2E_BASE_URL), and the demo data
 * from `trazabilidad/backend/seed_antifraud_demo.py` loaded right before the run.
 */
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env['E2E_BASE_URL'] ?? 'http://localhost:4200',
    screenshot: 'on',
    trace: 'retain-on-failure',
    viewport: { width: 1366, height: 900 },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1366, height: 900 } } }],
});
