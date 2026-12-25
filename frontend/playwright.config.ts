import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 90000,
  expect: { timeout: 20000 },
  use: {
    baseURL: process.env.EVIDRA_TEST_URL || "http://localhost:3000",
    trace: "retain-on-failure",
  },
});
