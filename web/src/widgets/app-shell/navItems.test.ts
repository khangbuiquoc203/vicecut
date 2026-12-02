import { describe, expect, it } from "vitest";

import { NAV_ITEMS, navItemFor } from "./navItems";

describe("navItems", () => {
  it("finds the page a path belongs to", () => {
    expect(navItemFor("/")?.key).toBe("nav.dashboard");
    expect(navItemFor("/clips/abc")?.key).toBe("nav.clips");
    expect(navItemFor("/settings/storage")?.key).toBe("nav.settings");
    expect(navItemFor("/clipsx")).toBeUndefined();
    expect(navItemFor("/setup")).toBeUndefined();
  });

  it("gives every page its own go-to key, never one the clip page uses", () => {
    const keys = NAV_ITEMS.map((item) => item.shortcut);
    expect(new Set(keys).size).toBe(keys.length);
    expect(keys.filter((key) => ["a", "r", "e"].includes(key))).toEqual([]);
  });
});
