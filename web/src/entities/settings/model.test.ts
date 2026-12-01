import { describe, expect, it } from "vitest";

import { currentValue, presetOf, sameValue, toPatch } from "./model";

const VALUES = { detection: { ratio_small_channel: 3, debounce_s: 45, min_chat_score: 0.45 }, ai: { min_viral_score: 6 } };
const PRESETS = [
  { name: "balanced", values: { ratio_small_channel: 3, debounce_s: 45, min_chat_score: 0.45 } },
  { name: "aggressive", values: { ratio_small_channel: 2.4, debounce_s: 30, min_chat_score: 0.35 } },
];

describe("settings model", () => {
  it("reads the draft first, then the saved value", () => {
    expect(currentValue(VALUES, {}, "ai.min_viral_score")).toBe(6);
    expect(currentValue(VALUES, { "ai.min_viral_score": 8 }, "ai.min_viral_score")).toBe(8);
  });

  it("builds a section patch", () => {
    expect(toPatch({ "ai.min_viral_score": 8, "ai.llm_model": "x", "live.max_sessions": 2 })).toEqual({
      ai: { min_viral_score: 8, llm_model: "x" },
      live: { max_sessions: 2 },
    });
  });

  it("derives the preset and falls back to custom when a knob is edited", () => {
    expect(presetOf(VALUES, {}, PRESETS)).toBe("balanced");
    const aggressive = { "detection.ratio_small_channel": 2.4, "detection.debounce_s": 30, "detection.min_chat_score": 0.35 };
    expect(presetOf(VALUES, aggressive, PRESETS)).toBe("aggressive");
    expect(presetOf(VALUES, { "detection.debounce_s": 50 }, PRESETS)).toBe("custom");
  });

  it("compares lists by value", () => {
    expect(sameValue(["a", "b"], ["a", "b"])).toBe(true);
    expect(sameValue(["a"], ["b"])).toBe(false);
  });
});
