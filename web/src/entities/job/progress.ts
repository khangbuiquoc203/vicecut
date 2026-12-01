import type { Job } from "./api";

export type JobDetail = NonNullable<Job["detail"]>;
export type Stage = JobDetail["stages"][number];
export type JobItem = JobDetail["items"][number];

const MB = 1_000_000;
const GB = 1_000_000_000;

/** `312.4 MB` for 312 400 000 bytes: megabytes (gigabytes from 10 GB) with one decimal. */
export function formatMegabytes(bytes: number): string {
  return bytes >= 10 * GB ? `${(bytes / GB).toFixed(1)} GB` : `${(bytes / MB).toFixed(1)} MB`;
}

/** `1m 23s`, `45s`, `1h 05m`: a remaining or elapsed time. */
export function formatSpan(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  if (whole >= 3600) {
    return `${Math.floor(whole / 3600)}h ${String(Math.floor((whole % 3600) / 60)).padStart(2, "0")}m`;
  }
  if (whole >= 60) return `${Math.floor(whole / 60)}m ${String(whole % 60).padStart(2, "0")}s`;
  return `${whole}s`;
}

/** `1:02:09` or `02:09`: a position in a video. */
export function formatClock(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  const h = Math.floor(whole / 3600);
  const mm = String(Math.floor((whole % 3600) / 60)).padStart(2, "0");
  const ss = String(whole % 60).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export type MetricPart =
  | { kind: "bytes"; done: string; total: string | null }
  | { kind: "speed"; perSecond: string }
  | { kind: "messages"; count: number }
  | { kind: "video"; done: string; total: string | null }
  | { kind: "realtime"; times: string };

/** What the running stage measures, ready to be put into words (bytes, speed, chat, video time). */
export function describeMetrics(stage: Stage): MetricPart[] {
  const m = stage.metrics;
  const parts: MetricPart[] = [];
  const bytesDone = m.bytes_done;
  if (bytesDone !== undefined) {
    const total = m.bytes_total;
    const scale = (total ?? bytesDone) >= 10 * GB ? GB : MB;
    const unit = scale === GB ? "GB" : "MB";
    parts.push({
      kind: "bytes",
      done: (bytesDone / scale).toFixed(1),
      total: total === undefined ? null : `${(total / scale).toFixed(1)} ${unit}`,
    });
  }
  if (m.bytes_per_s !== undefined) parts.push({ kind: "speed", perSecond: `${(m.bytes_per_s / MB).toFixed(1)} MB/s` });
  if (m.messages !== undefined) parts.push({ kind: "messages", count: m.messages });
  if (m.seconds_done !== undefined) {
    const total = m.seconds_total;
    parts.push({
      kind: "video",
      done: formatClock(m.seconds_done),
      total: total === undefined ? null : formatClock(total),
    });
  }
  if (m.speed_x !== undefined) parts.push({ kind: "realtime", times: m.speed_x.toFixed(1) });
  return parts;
}

export type Eta = { kind: "estimating" } | { kind: "left"; text: string } | { kind: "none" };

/** The remaining time: a number only when the server had enough data, else "estimating". */
export function describeEta(status: string, detail: JobDetail | null): Eta {
  if (status !== "running" && status !== "queued") return { kind: "none" };
  if (detail === null || detail.eta_s === null) return { kind: "estimating" };
  return { kind: "left", text: formatSpan(detail.eta_s) };
}

/** Seconds since the job started, as of `now` (ms); a finished job stops at its last update. */
export function elapsedSeconds(detail: JobDetail, finished: boolean, now: number): number {
  const start = new Date(detail.started_at).getTime();
  const end = finished ? new Date(detail.updated_at).getTime() : now;
  return Number.isNaN(start) || Number.isNaN(end) ? 0 : Math.max(0, (end - start) / 1000);
}

export function currentStage(detail: JobDetail | null): Stage | null {
  if (detail === null || detail.current_stage === null) return null;
  return detail.stages.find((s) => s.key === detail.current_stage) ?? null;
}

/** The short line for dashboards and toasts: the current stage's sentence, or the job's step. */
export function currentLine(job: Job): string {
  return currentStage(job.detail)?.detail || job.step;
}

export function failedStage(detail: JobDetail | null): Stage | null {
  return detail?.stages.find((s) => s.status === "failed") ?? null;
}
