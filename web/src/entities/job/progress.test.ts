import { describe, expect, it } from "vitest";

import type { Job } from "./api";
import {
  currentLine,
  describeEta,
  describeMetrics,
  elapsedSeconds,
  failedStage,
  formatClock,
  formatMegabytes,
  formatSpan,
  type JobDetail,
  type Stage,
} from "./progress";

const stage = (over: Partial<Stage> = {}): Stage => ({
  key: "downloading",
  status: "running",
  weight: 1,
  fraction: 0.4,
  detail: "Downloading the section",
  items_done: 1,
  items_total: 5,
  metrics: {},
  error: null,
  ...over,
});

const detail = (over: Partial<JobDetail> = {}): JobDetail => ({
  stages: [stage()],
  current_stage: "downloading",
  overall: 0.3,
  eta_s: null,
  started_at: "2026-11-22T10:00:00Z",
  updated_at: "2026-11-22T10:05:00Z",
  items: [],
  ...over,
});

describe("formatting", () => {
  it("shows megabytes with one decimal and gigabytes from 10 GB", () => {
    expect(formatMegabytes(312_400_000)).toBe("312.4 MB");
    expect(formatMegabytes(10_500_000_000)).toBe("10.5 GB");
  });
  it("formats spans and video positions", () => {
    expect([formatSpan(45), formatSpan(83), formatSpan(3900), formatSpan(-3)]).toEqual(["45s", "1m 23s", "1h 05m", "0s"]);
    expect([formatClock(129), formatClock(3729)]).toEqual(["02:09", "1:02:09"]);
  });
});

describe("describeMetrics", () => {
  it("turns download figures into done/total and speed", () => {
    const parts = describeMetrics(
      stage({ metrics: { bytes_done: 312_400_000, bytes_total: 820_000_000, bytes_per_s: 6_100_000 } }),
    );
    expect(parts).toEqual([
      { kind: "bytes", done: "312.4", total: "820.0 MB" },
      { kind: "speed", perSecond: "6.1 MB/s" },
    ]);
  });
  it("leaves the total out when it is unknown, never inventing one", () => {
    const parts = describeMetrics(stage({ metrics: { bytes_done: 5_000_000 } }));
    expect(parts).toEqual([{ kind: "bytes", done: "5.0", total: null }]);
  });
  it("covers chat, video time and the render speed", () => {
    const metrics = { messages: 8400, seconds_done: 129, seconds_total: 7390, speed_x: 2.44 };
    expect(describeMetrics(stage({ metrics }))).toEqual([
      { kind: "messages", count: 8400 },
      { kind: "video", done: "02:09", total: "2:03:10" },
      { kind: "realtime", times: "2.4" },
    ]);
  });
  it("is empty without metrics", () => {
    expect(describeMetrics(stage())).toEqual([]);
  });
});

describe("describeEta", () => {
  it("says estimating while a running job has no number", () => {
    expect(describeEta("running", detail())).toEqual({ kind: "estimating" });
    expect(describeEta("queued", null)).toEqual({ kind: "estimating" });
  });
  it("shows the time left once the server has one", () => {
    expect(describeEta("running", detail({ eta_s: 83 }))).toEqual({ kind: "left", text: "1m 23s" });
  });
  it("shows nothing for a finished job", () => {
    expect(describeEta("succeeded", detail({ eta_s: 0 }))).toEqual({ kind: "none" });
  });
});

describe("elapsedSeconds", () => {
  it("counts up to now while running and stops at the last update when finished", () => {
    const d = detail();
    const now = new Date("2026-11-22T10:10:00Z").getTime();
    expect(elapsedSeconds(d, false, now)).toBe(600);
    expect(elapsedSeconds(d, true, now)).toBe(300);
    expect(elapsedSeconds(detail({ started_at: "nope" }), false, now)).toBe(0);
  });
});

describe("currentLine and failedStage", () => {
  const job = (d: JobDetail | null, step = "Working"): Job => ({
    id: "1",
    kind: "scan_vod",
    status: "running",
    progress: 0.3,
    step,
    error: null,
    result_ref: null,
    params: {},
    created_at: "",
    updated_at: "",
    detail: d,
  });
  it("uses the current stage's sentence and falls back to the step", () => {
    expect(currentLine(job(detail()))).toBe("Downloading the section");
    expect(currentLine(job(null))).toBe("Working");
    expect(currentLine(job(detail({ current_stage: null })))).toBe("Working");
  });
  it("finds the failed stage", () => {
    const failed = stage({ status: "failed", error: "boom" });
    expect(failedStage(detail({ stages: [stage({ status: "done" }), failed] }))).toBe(failed);
    expect(failedStage(null)).toBeNull();
  });
});
