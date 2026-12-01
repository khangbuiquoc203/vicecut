import type { StorybookConfig } from "@storybook/react-vite";

// Components are shown against the real design tokens; a11y is enforced by e2e/stories.spec.ts.
const config: StorybookConfig = {
  stories: ["../src/**/*.stories.tsx"],
  addons: ["@storybook/addon-a11y"],
  framework: "@storybook/react-vite",
  // no telemetry. Storybook collects anonymous usage data unless switched off here.
  core: { disableTelemetry: true, enableCrashReports: false },
};

export default config;
