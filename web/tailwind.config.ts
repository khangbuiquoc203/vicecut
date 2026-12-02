import type { Config } from "tailwindcss";

// Every colour, font and radius maps to a token in src/shared/ui/tokens.css. Tailwind's
// default palette is removed so components cannot use colours outside the design system.
const token = (name: string) => `var(--${name})`;

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    colors: {
      transparent: "transparent",
      current: "currentColor",
      bg: token("bg"),
      surface: token("surface"),
      "surface-muted": token("surface-muted"),
      border: token("border"),
      "border-strong": token("border-strong"),
      text: token("text"),
      "text-secondary": token("text-secondary"),
      "text-tertiary": token("text-tertiary"),
      accent: token("accent"),
      "accent-strong": token("accent-strong"),
      "accent-strong-hover": token("accent-strong-hover"),
      "on-accent": token("on-accent"),
      "accent-subtle": token("accent-subtle"),
      success: token("success"),
      warning: token("warning"),
      danger: token("danger"),
      info: token("info"),
    },
    fontFamily: {
      serif: ['"Source Serif 4"', "Georgia", "serif"],
      sans: ['"Be Vietnam Pro"', "system-ui", "sans-serif"],
      mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
    },
    fontSize: {
      meta: ["12px", { lineHeight: "18px" }],
      body: ["14px", { lineHeight: "22px" }],
      h3: ["16px", { lineHeight: "24px" }],
      h2: ["22px", { lineHeight: "30px" }],
      display: ["32px", { lineHeight: "40px" }],
      stat: ["36px", { lineHeight: "40px" }],
    },
    borderRadius: { none: "0", sm: "6px", md: "10px", lg: "14px", full: "9999px" },
    boxShadow: { none: "none", float: "var(--shadow-float)" },
    extend: {
      spacing: { sidebar: "240px", "sidebar-collapsed": "64px" },
      maxWidth: { content: "1280px" },
      transitionDuration: { fast: "150ms", popover: "200ms" },
    },
  },
  plugins: [],
} satisfies Config;
