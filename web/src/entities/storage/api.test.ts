import { describe, expect, it } from "vitest";

import { type Storage, storageNeedsAttention } from "./api";

const GB = 1024 ** 3;
const at = (used: number, limit = 50): Storage => ({
  used_bytes: used * GB,
  limit_bytes: limit * GB,
  keep_days: 30,
  over_limit: limit > 0 && used > limit,
  freeable_bytes: 0,
  parts: [],
});

describe("storageNeedsAttention", () => {
  it("asks for attention from 90% of the limit on, and when full", () => {
    expect(storageNeedsAttention(at(40))).toBe(false);
    expect(storageNeedsAttention(at(45))).toBe(true);
    expect(storageNeedsAttention(at(60))).toBe(true);
  });

  it("never without a limit or before the size is known", () => {
    expect(storageNeedsAttention(at(900, 0))).toBe(false);
    expect(storageNeedsAttention(undefined)).toBe(false);
  });
});
