import { describe, expect, it } from "vitest";

import { neighbour, stepIndex } from "./steps";

const STEPS = ["welcome", "system", "models"];

describe("wizard steps", () => {
  it("finds a step and falls back to the first for an unknown one", () => {
    expect(stepIndex(STEPS, "models")).toBe(2);
    expect(stepIndex(STEPS, "nope")).toBe(0);
  });

  it("moves to the next and previous step and stops at the ends", () => {
    expect(neighbour(STEPS, "welcome", 1)).toBe("system");
    expect(neighbour(STEPS, "models", -1)).toBe("system");
    expect(neighbour(STEPS, "welcome", -1)).toBe("welcome");
    expect(neighbour(STEPS, "models", 1)).toBe("models");
  });
});
