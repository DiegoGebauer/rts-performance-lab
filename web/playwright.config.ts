import { defineConfig } from "@playwright/test";

const uiUrl = "http://localhost:3000";
const apiUrl = "http://localhost:8100";
const reuseExistingServer = process.env.RTSLAB_E2E_REUSE_SERVERS === "1";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { baseURL: uiUrl, channel: "msedge" },
  webServer: [
    {
      command: "node e2e/fake-api.mjs",
      url: `${apiUrl}/api/health`,
      reuseExistingServer,
      env: { NEXT_TELEMETRY_DISABLED: "1" },
    },
    {
      command: "npm run dev -- --hostname localhost --webpack",
      url: uiUrl,
      timeout: 120_000,
      reuseExistingServer,
      env: { NEXT_TELEMETRY_DISABLED: "1", NEXT_PUBLIC_API_URL: apiUrl },
    },
  ],
});
