import { defineConfig, devices } from "@playwright/test";

const url = "http://localhost:4173/seoul-local-shops-pipeline/";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  workers: 3,
  use: { baseURL: url, actionTimeout: 15_000 },
  projects: [
    { name: "chromium", use: devices["Desktop Chrome"] },
    { name: "firefox", use: devices["Desktop Firefox"] },
  ],
  webServer: { command: "npm run preview -- --strictPort", url },
});
