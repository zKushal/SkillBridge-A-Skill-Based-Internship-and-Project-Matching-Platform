import { defineConfig } from "@playwright/test";

/**
 * End-to-end tests run against a RUNNING stack (frontend + backend + worker + Mailpit).
 * Start it with start.bat (Windows) or the commands in docs/INSTALL.md, then: npm run e2e
 * Env: E2E_BASE_URL (default http://localhost:3000), MAILPIT_URL (default http://localhost:8025),
 *      E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD (an existing admin) or E2E_ADMIN_CMD (command that creates one; see global-setup).
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    ...(process.env.E2E_CHROME_PATH ? { launchOptions: { executablePath: process.env.E2E_CHROME_PATH } } : { channel: process.env.E2E_CHANNEL || "chrome" }),
  },
});
