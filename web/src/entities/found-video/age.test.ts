import { describe, expect, it } from "vitest";

import { videoAge, videoLength } from "./age";

const NOW = Date.parse("2026-11-26T12:00:00Z");

describe("videoAge", () => {
  it("counts hours under two days, then days", () => {
    expect(videoAge("2026-11-26T09:30:00Z", NOW)).toEqual({ hours: 2 });
    expect(videoAge("2026-11-24T13:00:00Z", NOW)).toEqual({ hours: 47 });
    expect(videoAge("2026-11-22T12:00:00Z", NOW)).toEqual({ days: 4 });
  });

  it("never goes negative and survives a bad date", () => {
    expect(videoAge("2026-11-27T12:00:00Z", NOW)).toEqual({ hours: 0 });
    expect(videoAge("not a date", NOW)).toEqual({ hours: 0 });
  });
});

describe("videoLength", () => {
  it("shows hours only when there are some", () => {
    expect(videoLength(10_920)).toBe("3:02:00");
    expect(videoLength(605)).toBe("10:05");
    expect(videoLength(-3)).toBe("0:00");
  });
});
