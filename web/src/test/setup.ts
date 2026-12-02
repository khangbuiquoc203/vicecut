import "@testing-library/jest-dom/vitest";
import { cleanup, type RenderOptions } from "@testing-library/react";
import { createElement, type ComponentType, type ReactNode } from "react";
import { afterEach, vi } from "vitest";

// Components render inside the Radix theme, as in the app: Radix's menus, selects and dialogs
// read it and refuse to render without one. A test's own wrapper goes inside it.
vi.mock("@testing-library/react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@testing-library/react")>();
  const { Theme } = await import("@radix-ui/themes");
  const render = (ui: ReactNode, options?: RenderOptions) => {
    const inner: ComponentType<{ children: ReactNode }> | undefined = options?.wrapper;
    const wrapper = ({ children }: { children: ReactNode }) => createElement(Theme, null, inner ? createElement(inner, null, children) : children);
    return actual.render(ui, { ...options, wrapper });
  };
  return { ...actual, render };
});

// Vitest runs without globals, so Testing Library cannot unmount between tests by itself.
afterEach(() => cleanup());

// jsdom has no scrolling; the router scrolls to the top after navigation.
window.scrollTo = () => undefined;

// Radix (select, menus, tooltips) uses browser APIs jsdom lacks: pointer capture, scrolling an
// item into view, and size observers. No-ops are enough for behaviour tests.
Element.prototype.hasPointerCapture = () => false;
Element.prototype.setPointerCapture = () => undefined;
Element.prototype.releasePointerCapture = () => undefined;
Element.prototype.scrollIntoView = () => undefined;
globalThis.ResizeObserver ??= class {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
};
