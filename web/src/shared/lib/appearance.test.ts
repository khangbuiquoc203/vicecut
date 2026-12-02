import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setAppearanceChoice, useAppearance, useAppearanceChoice } from "./appearance";

function systemPrefersDark(dark: boolean) {
  vi.stubGlobal("matchMedia", () => ({ matches: dark, addEventListener: () => undefined, removeEventListener: () => undefined }));
}

beforeEach(() => {
  localStorage.clear();
  setAppearanceChoice("dark"); // the module keeps the page's last pick
  localStorage.clear();
});
afterEach(() => vi.unstubAllGlobals());

describe("appearance", () => {
  it("is dark until the user picks another, and remembers the pick", () => {
    systemPrefersDark(false);
    const { result } = renderHook(() => ({ choice: useAppearanceChoice(), shown: useAppearance() }));
    expect(result.current).toEqual({ choice: "dark", shown: "dark" });
    act(() => setAppearanceChoice("light"));
    expect(result.current).toEqual({ choice: "light", shown: "light" });
    expect(localStorage.getItem("vicecut.appearance")).toBe("light");
  });

  it("follows the system when asked to", () => {
    systemPrefersDark(true);
    localStorage.setItem("vicecut.appearance", "system");
    const { result } = renderHook(() => useAppearance());
    expect(result.current).toBe("dark");
  });

  it("ignores a stored value it does not know, and storage that throws", () => {
    systemPrefersDark(false);
    localStorage.setItem("vicecut.appearance", "neon");
    expect(renderHook(() => useAppearanceChoice()).result.current).toBe("dark");
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const { result } = renderHook(() => useAppearanceChoice());
    expect(result.current).toBe("dark");
    act(() => setAppearanceChoice("light"));
    expect(result.current).toBe("light"); // lasts for this page
    vi.restoreAllMocks();
  });
});
