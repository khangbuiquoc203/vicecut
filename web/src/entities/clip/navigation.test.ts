import { describe, expect, it } from "vitest";

import { clipTab, clipView, nextClipId, sourceUrl } from "./navigation";

describe("clipTab", () => {
  it("reads a known tab and falls back to the review tab", () => {
    expect(clipTab({ tab: "rejected" })).toBe("rejected");
    expect(clipTab({ tab: "nope" })).toBe("pending");
    expect(clipTab({})).toBe("pending");
  });
});

describe("nextClipId", () => {
  it("is the clip after the current one", () => {
    expect(nextClipId(["a", "b", "c"], "b")).toBe("c");
    expect(nextClipId(["a", "b", "c"], "c")).toBeNull();
  });

  it("is the first one left once the current clip left the tab", () => {
    expect(nextClipId(["a", "c"], "b")).toBe("a");
    expect(nextClipId([], "b")).toBeNull();
  });
});

describe("sourceUrl", () => {
  it("links to the second the clip starts at", () => {
    expect(sourceUrl("dQw4w9WgXcQ", 754.6)).toBe("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=754s");
    expect(sourceUrl("dQw4w9WgXcQ", 0)).toBe("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
  });

  it("has no link for a video that is not on YouTube", () => {
    expect(sourceUrl("demo0", 12)).toBeNull();
  });
});

describe("clipView", () => {
  it("is the grid unless the URL asks for the table", () => {
    expect(clipView({})).toBe("grid");
    expect(clipView({ view: "table" })).toBe("table");
    expect(clipView({ view: "cards" })).toBe("grid");
  });
});
