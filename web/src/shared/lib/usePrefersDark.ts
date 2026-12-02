import { useSyncExternalStore } from "react";

const QUERY = "(prefers-color-scheme: dark)";

function canAsk(): boolean {
  return typeof window.matchMedia === "function";
}

function subscribe(onChange: () => void): () => void {
  if (!canAsk()) return () => undefined;
  const media = window.matchMedia(QUERY);
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}

function prefersDark(): boolean {
  return canAsk() && window.matchMedia(QUERY).matches;
}

/** Whether the system asks for dark colours, kept up to date when the user switches. */
export function usePrefersDark(): boolean {
  return useSyncExternalStore(subscribe, prefersDark, () => false);
}
