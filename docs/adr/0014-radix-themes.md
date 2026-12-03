# ADR 0014: The Studio UI is built on Radix Themes with ViceCut's own theme

- Date: 2026-12-02
- Status: accepted (decision of the project owner)

## Context

The owner wants Studio to look and behave like a finished commercial product, consistent on every
screen, without the generic look of an untouched component kit. The hand-written components in
`shared/ui` cover the basics but miss behaviour a product needs (menus with arrow keys, toasts with
undo, comboboxes, tooltips), and each screen styles details its own way.

Options weighed: shadcn/ui (needs React 19 and Tailwind 4 for current releases, and its defaults are
the look we want to avoid), React Aria Components (best accessibility, but every component styled by
hand), daisyUI (CSS only, no behaviour), Mantine or MUI (own styling systems, recognisable looks).
Radix Themes ships a complete set of accessible, styled components, works with React 18, and is
themed through CSS custom properties, which is how `tokens.css` already works.

## Decision

- `@radix-ui/themes` (MIT) is the component layer. `shared/ui` stays the only place that imports it:
  features and pages keep importing ViceCut components from `@/shared/ui`, whose insides move to Radix
  one by one. Toasts come from `@radix-ui/react-toast` and the command palette from `cmdk`, both MIT and
  built on the same primitives, when those phases arrive.
- **Radix's own colours, not invented ones** (decision of the project owner: the preset scales are
  designed to work together):
  - amber as the accent, the sun of the logo, with sand, the grey Radix pairs with amber. Of Radix's
    warm accents only amber and yellow take dark text on their solid step, so only they give buttons
    4.5:1; orange, tomato, crimson and pink stay near 3:1 under white text;
  - each step used as Radix intends: 9 for solid fills, 11 for coloured text (links), and the
    `highContrast` prop (step 12 text) on badges, callouts and the destructive button, where step 11
    on a tint falls short of 4.5:1; a link inside a callout takes the callout's text, underlined;
  - Be Vietnam Pro for text (made for Vietnamese, replaces Inter), Source Serif 4 for headings;
  - one signature: the logo's sunset as a gradient of Radix's amber, orange and crimson, on progress
    only.
- **Dark is the main theme** of a studio for watching video; light stays complete and both are checked
  by the accessibility tests. Studio opens dark; the theme menu in the top bar switches to light or
  to the system's setting, and the browser remembers the pick.
- **Tailwind and Radix:** Tailwind does layout and spacing, Radix does components. CSS order is
  Tailwind's reset, Radix tokens and components, ViceCut tokens, Tailwind components and utilities.
  Only the colour scales in use are loaded, and neither Radix's `layout.css` nor `utilities.css`, so
  spacing is written with `className`, never with Radix's `m`, `p` or `gap` props.
- **Tokens:** the rule "colours, sizes and spacing only from tokens" now counts Radix's props
  (`color="red"`, `size="2"`, `variant="soft"`) as tokens. Hex values appear only in `tokens.css`.

## Consequences

- Measured when the migration ended (gzipped, `vite build`): the stylesheet grew from 6.4 kB to
  49.6 kB and the script from 170.6 kB to 214.9 kB, about 88 kB in all, for the full component set,
  the command palette and the theme. Studio is served from the same machine, so this costs little.
- A Radix `Select` is a combobox, not a native `<select>`, so end-to-end tests that pick options
  change when a screen moves to it; jsdom needs the pointer polyfills Radix expects.
- The migration runs in phases (theme, shared components, app shell, main screens, the rest, visual
  regression tests), each one a pull request with all gates green and before/after screenshots.
- Going back means restoring `shared/ui` and `tokens.css`; features and pages do not change.
