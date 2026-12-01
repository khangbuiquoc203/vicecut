import { describe, expect, it } from "vitest";

import { formatDateTime, formatDuration, formatPercent } from "./format";

describe("format", () => {
  it("formats durations as m:ss", () => {
    expect(formatDuration(45)).toBe("0:45");
    expect(formatDuration(125.4)).toBe("2:05");
    expect(formatDuration(-3)).toBe("0:00");
  });

  it("clamps progress to 0–100 %", () => {
    expect(formatPercent(0.426)).toBe("43%");
    expect(formatPercent(2)).toBe("100%");
  });

  it("shows a dash for missing or invalid times", () => {
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime("not a date")).toBe("—");
  });
});
