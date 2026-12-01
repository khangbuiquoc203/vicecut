import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Dev: `npm run dev` proxies /api to `vicecut serve` (default 127.0.0.1:8080).
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5173,
    proxy: { "/api": { target: "http://127.0.0.1:8080", changeOrigin: false } },
  },
  // assetsInlineLimit 0: fonts stay files under /assets — the CSP (default-src 'self') blocks data: URIs.
  build: { outDir: "dist", sourcemap: false, assetsInlineLimit: 0 },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"], // e2e/*.spec.ts belong to Playwright
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    // features and entities >= 85 %. Barrel files (index.ts) hold no logic.
    coverage: {
      provider: "v8",
      include: ["src/features/**", "src/entities/**"],
      exclude: ["**/*.test.*", "**/*.stories.*", "**/index.ts"],
      thresholds: { lines: 85, functions: 85, branches: 80, statements: 85 },
    },
  },
});
