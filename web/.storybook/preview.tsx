import type { Decorator, Preview } from "@storybook/react-vite";

import "../src/app/styles.css";
import "../src/shared/i18n";
import { ThemeRoot, type Appearance } from "../src/shared/ui";

function isAppearance(value: unknown): value is Appearance {
  return value === "light" || value === "dark";
}

/** The toolbar's Theme switch goes through the same theme root as the app. */
const withTheme: Decorator = (Story, context) => {
  const appearance: Appearance = isAppearance(context.globals.theme) ? context.globals.theme : "light";
  return (
    <ThemeRoot appearance={appearance}>
      <div className="min-h-screen bg-bg p-6 text-text">
        <Story />
      </div>
    </ThemeRoot>
  );
};

const preview: Preview = {
  decorators: [withTheme],
  globalTypes: {
    theme: {
      description: "Colour theme",
      toolbar: { title: "Theme", icon: "circlehollow", items: ["light", "dark"], dynamicTitle: true },
    },
  },
  // a11y is checked by e2e/stories.spec.ts: the addon must not run axe concurrently in the iframe.
  initialGlobals: { theme: "light", a11y: { manual: true } },
  parameters: { layout: "fullscreen", controls: { disable: true } },
};

export default preview;
