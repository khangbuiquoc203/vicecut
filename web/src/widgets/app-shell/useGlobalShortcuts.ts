import { useNavigate } from "@tanstack/react-router";
import { useEffect } from "react";

import { isPlainShortcut } from "@/shared/lib";

import { NAV_ITEMS } from "./navItems";

const SEQUENCE_MS = 1500;

/** Ctrl/Cmd+K opens the palette, "?" the shortcut list, "g" then a letter goes to a page.
 * Registered before any page's own keys, so the second key of "g …" is marked as used and a
 * page shortcut on the same letter does not fire. */
export function useGlobalShortcuts({ onPalette, onHelp }: { onPalette: () => void; onHelp: () => void }) {
  const navigate = useNavigate();
  useEffect(() => {
    let pendingSince = 0;
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        onPalette();
        return;
      }
      if (!isPlainShortcut(event)) return;
      if (event.key === "?") {
        onHelp();
        return;
      }
      if (Date.now() - pendingSince < SEQUENCE_MS) {
        pendingSince = 0;
        event.preventDefault();
        const item = NAV_ITEMS.find((candidate) => candidate.shortcut === event.key.toLowerCase());
        if (item) void navigate({ to: item.to });
        return;
      }
      if (event.key === "g") pendingSince = Date.now();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [navigate, onPalette, onHelp]);
}
