import { describe, expect, it } from "vitest";

import type { Job } from "./api";
import { jobSubject } from "./subject";

function job(params: Record<string, string>): Job {
  const now = new Date().toISOString();
  return { id: "j", kind: "scan_vod", status: "running", progress: 0, step: "", error: null, result_ref: null, params, created_at: now, updated_at: now, detail: null };
}

describe("jobSubject", () => {
  it("prefers the video title, then the video id, then the link", () => {
    expect(jobSubject(job({ url: "https://www.youtube.com/watch?v=abcdefghijk", title: "GTA VI #6" }))).toBe("GTA VI #6");
    expect(jobSubject(job({ url: "https://youtu.be/abcdefghijk?t=3" }))).toBe("abcdefghijk");
    expect(jobSubject(job({ url: "https://example.com/x" }))).toBe("https://example.com/x");
    expect(jobSubject(job({}))).toBeNull();
  });
});
