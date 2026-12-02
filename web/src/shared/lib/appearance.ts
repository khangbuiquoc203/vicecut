import { useSyncExternalStore } from "react";

import { usePrefersDark } from "./usePrefersDark";

export type AppearanceChoice = "dark" | "light" | "system";

const KEY = "vicecut.appearance";
const CHOICES: readonly string[] = ["dark", "light", "system"];
const listeners = new Set<() => void>();
let picked: AppearanceChoice | null = null; // this page's pick, for when storage is blocked

function isChoice(value: unknown): value is AppearanceChoice {
  return typeof value === "string" && CHOICES.includes(value);
}

/** The stored pick; dark when there is none (ADR 0014). */
function readChoice(): AppearanceChoice {
  try {
    const stored = localStorage.getItem(KEY);
    if (isChoice(stored)) return stored;
  } catch {
    // blocked storage: fall back to this page's pick
  }
  return picked ?? "dark";
}

function subscribe(onChange: () => void): () => void {
  listeners.add(onChange);
  const onStorage = (event: StorageEvent) => event.key === KEY && onChange(); // another tab
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onStorage);
  };
}

/** Remember the user's pick (a convenience: if storage is blocked it lasts until reload). */
export function setAppearanceChoice(choice: AppearanceChoice): void {
  picked = choice;
  try {
    localStorage.setItem(KEY, choice);
  } catch {
    // private window or blocked storage: the pick still applies to this page
  }
  listeners.forEach((listener) => listener());
}

export function useAppearanceChoice(): AppearanceChoice {
  return useSyncExternalStore(subscribe, readChoice, () => "dark");
}

/** The theme to show: the pick, or the system's when the pick is "system". */
export function useAppearance(): "dark" | "light" {
  const choice = useAppearanceChoice();
  const prefersDark = usePrefersDark();
  if (choice === "system") return prefersDark ? "dark" : "light";
  return choice;
}
