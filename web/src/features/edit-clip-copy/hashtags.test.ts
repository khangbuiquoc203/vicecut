import { describe, expect, it } from "vitest";

import { formatHashtags, parseHashtags } from "./hashtags";

describe("hashtags", () => {
  it("splits on spaces and commas, adds '#', drops duplicates", () => {
    expect(parseHashtags(" gaming, #vn  #Gaming,,#cười ")).toEqual(["#gaming", "#vn", "#cười"]);
    expect(parseHashtags("  ")).toEqual([]);
    expect(parseHashtags("# ## #ok")).toEqual(["#ok"]);
  });

  it("round-trips through the text field", () => {
    expect(formatHashtags(["#a", "b"])).toBe("#a #b");
    expect(parseHashtags(formatHashtags(["#a", "#b"]))).toEqual(["#a", "#b"]);
  });
});
