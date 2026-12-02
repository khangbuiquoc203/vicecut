import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { usePrefersDark } from "./usePrefersDark";

type Listener = () => void;

/** A stand-in for the browser's colour-scheme media query that a test can flip. */
function fakeMedia(initial: boolean) {
  const listeners = new Set<Listener>();
  const media = {
    matches: initial,
    addEventListener: (_: string, listener: Listener) => listeners.add(listener),
    removeEventListener: (_: string, listener: Listener) => listeners.delete(listener),
  };
  vi.stubGlobal("matchMedia", (query: string) => (query === "(prefers-color-scheme: dark)" ? media : { ...media, matches: false }));
  return {
    flip(dark: boolean) {
      media.matches = dark;
      listeners.forEach((listener) => listener());
    },
    listening: () => listeners.size,
  };
}

afterEach(() => vi.unstubAllGlobals());

describe("usePrefersDark", () => {
  it("follows the system colour scheme as it changes, and stops listening when unmounted", () => {
    const media = fakeMedia(true);
    const { result, unmount } = renderHook(() => usePrefersDark());
    expect(result.current).toBe(true);
    act(() => media.flip(false));
    expect(result.current).toBe(false);
    unmount();
    expect(media.listening()).toBe(0);
  });

  it("is light where the browser cannot tell", () => {
    vi.stubGlobal("matchMedia", undefined);
    const { result } = renderHook(() => usePrefersDark());
    expect(result.current).toBe(false);
  });
});
