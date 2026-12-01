import { describe, expect, it } from "vitest";

import { formatBytes } from "./bytes";

describe("formatBytes", () => {
  it.each([
    [0, "0 B"],
    [900, "900 B"],
    [5 * 1024 ** 2, "5 MB"],
    [12.34 * 1024 ** 3, "12.3 GB"],
    [150 * 1024 ** 3, "150 GB"],
    [2 * 1024 ** 4, "2.0 TB"],
  ])("%d bytes reads %s", (bytes, text) => {
    expect(formatBytes(bytes)).toBe(text);
  });
});
