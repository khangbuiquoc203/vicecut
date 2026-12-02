import { existsSync } from "node:fs";

import { defineConfig, devices } from "@playwright/test";

// E2E runs against `vicecut serve --demo` (simulated adapters: no YouTube, Ollama or TikTok).
// Build the SPA first (`npm run build`) and make `vicecut` reachable, or set VICECUT_BIN.
const bin = process.env.VICECUT_BIN ?? "vicecut";
const APP = "http://127.0.0.1:4173";
const AUTH = "http://127.0.0.1:4174";
const SETUP = "http://127.0.0.1:4175";
const STORIES = "http://127.0.0.1:6006";
const VISUAL = "http://127.0.0.1:4176";

function demoServer(url: string, port: number, extra = "") {
  return {
    command: `"${bin}" serve --demo --port ${port} ${extra}`.trim(),
    url: `${url}/api/v1/healthz`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  };
}

/** Only when `npm run build-storybook` has been run, so the app tests do not depend on it. */
function storybookServer() {
  if (!existsSync("storybook-static")) return [];
  return [
    {
      command: "npx vite preview --outDir storybook-static --port 6006 --strictPort --host 127.0.0.1",
      url: `${STORIES}/index.json`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ];
}

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : [["list"]],
  use: { ...devices["Desktop Chrome"], trace: "retain-on-failure" },
  webServer: [
    demoServer(APP, 4173),
    demoServer(AUTH, 4174),
    demoServer(SETUP, 4175, "--first-run"),
    demoServer(VISUAL, 4176),
    ...storybookServer(),
  ],
  projects: [
    // The app tests pick the theme through the browser's colour scheme: Studio's own default is
    // dark, so they start with the "same as the system" choice stored (shell.spec checks the default).
    { name: "app", testIgnore: /(auth|stories|setup|visual)\.spec/, use: { baseURL: APP, storageState: "e2e/appearance.json" } },
    { name: "auth", testMatch: /auth\.spec/, use: { baseURL: AUTH } },
    { name: "setup", testMatch: /setup\.spec/, use: { baseURL: SETUP } },
    { name: "stories", testMatch: /stories\.spec/, use: { baseURL: STORIES } },
    // Screenshots compared with recorded ones, on a demo server no other test changes.
    { name: "visual", testMatch: /visual\.spec/, use: { baseURL: VISUAL, storageState: "e2e/appearance.json" } },
  ],
});
