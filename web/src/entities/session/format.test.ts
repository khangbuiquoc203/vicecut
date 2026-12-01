import { describe, expect, it } from "vitest";

import { formatElapsed, watchUrl } from "./format";

const START = "2026-11-22T10:00:00Z";
const at = (minutes: number) => new Date(START).getTime() + minutes * 60_000;

describe("formatElapsed", () => {
  it("shows minutes under an hour and hours with padded minutes after", () => {
    expect(formatElapsed(START, at(0))).toBe("0 min");
    expect(formatElapsed(START, at(12))).toBe("12 min");
    expect(formatElapsed(START, at(65))).toBe("1 h 05 min");
    expect(formatElapsed(START, at(190))).toBe("3 h 10 min");
  });

  it("never goes negative when the clocks disagree", () => {
    expect(formatElapsed(START, at(-5))).toBe("0 min");
  });

  it("shows a dash for an unreadable time", () => {
    expect(formatElapsed("not a date", at(1))).toBe("—");
  });
});

describe("watchUrl", () => {
  it("is built from the video id and encodes it", () => {
    expect(watchUrl("abc123")).toBe("https://www.youtube.com/watch?v=abc123");
    expect(watchUrl("a&b=c")).toBe("https://www.youtube.com/watch?v=a%26b%3Dc");
  });
});
