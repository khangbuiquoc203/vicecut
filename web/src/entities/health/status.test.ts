import { describe, expect, it } from "vitest";

import { healthTone } from "./status";

describe("healthTone", () => {
  it("is calm when fine and louder the worse it gets", () => {
    expect(healthTone("ok")).toBe("success");
    expect(healthTone("info")).toBe("info");
    expect(healthTone("warning")).toBe("warning");
    expect(healthTone("blocker")).toBe("danger");
  });
});
