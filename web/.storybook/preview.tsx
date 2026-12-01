import type { Decorator, Preview } from "@storybook/react-vite";

import "../src/app/styles.css";
import "../src/shared/i18n";

type Theme = "light" | "dark";

function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

/** The toolbar's Theme switch sets the same attribute the app's dark tokens listen to. */
const withTheme: Decorator = (Story, context) => {
  const theme: Theme = isTheme(context.globals.theme) ? context.globals.theme : "light";
  document.documentElement.dataset.theme = theme;
  return (
    <div className="bg-bg p-6 text-text">
      <Story />
    </div>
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
