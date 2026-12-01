import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Vitest runs without globals, so Testing Library cannot unmount between tests by itself.
afterEach(() => cleanup());

// jsdom has no scrolling; the router scrolls to the top after navigation.
window.scrollTo = () => undefined;
