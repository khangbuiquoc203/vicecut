import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import type { Job, JobDetail, Stage } from "@/entities/job";
import "@/shared/i18n";

import { JobPanel } from "./JobPanel";

const stage = (key: string, over: Partial<Stage> = {}): Stage => ({
  key,
  status: "pending",
  weight: 1,
  fraction: 0,
  detail: "",
  items_done: 0,
  items_total: null,
  metrics: {},
  error: null,
  ...over,
});

const DONE = { status: "done", fraction: 1 } as const;

const detail = (over: Partial<JobDetail> = {}): JobDetail => ({
  stages: [
    stage("metadata", DONE),
    stage("chat_replay", DONE),
    stage("detecting", DONE),
    stage("downloading", {
      status: "running",
      fraction: 0.38,
      detail: "Downloading the section 02:14:30-02:16:10 (clip 2/5)",
      items_done: 1,
      items_total: 5,
      metrics: { bytes_done: 312_400_000, bytes_total: 820_000_000, bytes_per_s: 6_100_000 },
    }),
    stage("transcribing"),
    stage("rating"),
    stage("rendering"),
  ],
  current_stage: "downloading",
  overall: 0.42,
  eta_s: 83,
  started_at: new Date(Date.now() - 125_000).toISOString(),
  updated_at: new Date().toISOString(),
  items: [
    { key: "m1", label: "12:41 · chat score 8.0", status: "done", clip_id: "m1", reason: null },
    { key: "m2", label: "47:09 · chat score 7.0", status: "rejected", clip_id: null, reason: "score 4: lacks context" },
    { key: "m3", label: "1:02:17 · chat score 9.0", status: "running", clip_id: null, reason: null },
  ],
  ...over,
});

const job = (over: Partial<Job> = {}): Job => ({
  id: "j1",
  kind: "scan_vod",
  status: "running",
  progress: 0.42,
  step: "Downloading",
  error: null,
  result_ref: null,
  params: {},
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  detail: detail(),
  ...over,
});

function nth<T>(items: T[], index: number): T {
  const item = items[index];
  if (item === undefined) throw new Error(`no item at ${index}`);
  return item;
}

const cancelled: string[] = [];
const server = setupServer(
  http.get(/\/api\/v1\/jobs\/j1\/events$/, () =>
    HttpResponse.json([
      { at: "2026-11-22T10:00:01Z", message: "Downloading section 02:14:30-02:16:10" },
      { at: "2026-11-22T10:00:09Z", message: "Moment 47:09 rejected by AI: score 4: lacks context" },
    ]),
  ),
  http.post(/\/api\/v1\/jobs\/j1:cancel$/, () => {
    cancelled.push("j1");
    return HttpResponse.json(job({ status: "cancelled" }), { status: 202 });
  }),
  http.get(/\/api\/v1\/jobs$/, () => HttpResponse.json([])),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  cancelled.length = 0;
});
afterAll(() => server.close());

async function show(value: Job) {
  const rootRoute = createRootRoute();
  const route = createRoute({ getParentRoute: () => rootRoute, path: "/", component: () => <JobPanel job={value} /> });
  const clip = createRoute({ getParentRoute: () => rootRoute, path: "/clips/$clipId", component: () => <p>clip</p> });
  const router = createRouter({
    routeTree: rootRoute.addChildren([route, clip]),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: "Scan video" });
}

describe("JobPanel while running", () => {
  it("shows the overall bar, time spent and time left", async () => {
    await show(job());
    expect(screen.getByText("42%")).toBeInTheDocument();
    expect(screen.getByText(/Elapsed 2m 0\ds/)).toBeInTheDocument();
    expect(screen.getByText(/~1m 23s left/)).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Overall progress" })).toHaveAttribute("aria-valuenow", "42");
  });

  it("lists every stage with its state and marks the current one", async () => {
    await show(job());
    const stages = within(screen.getByRole("list", { name: "Stages" })).getAllByRole("listitem");
    expect(stages).toHaveLength(7);
    expect(within(nth(stages, 0)).getByText(/Video details/)).toBeInTheDocument();
    expect(within(nth(stages, 0)).getByText(/Done/)).toHaveClass("sr-only");
    expect(stages[3]).toHaveAttribute("aria-current", "step");
    expect(within(nth(stages, 4)).getByText(/Waiting/)).toBeInTheDocument();
  });

  it("shows the running stage's sentence, clip count and download figures", async () => {
    await show(job());
    const current = nth(within(screen.getByRole("list", { name: "Stages" })).getAllByRole("listitem"), 3);
    expect(within(current).getByText("Downloading the section 02:14:30-02:16:10 (clip 2/5)")).toBeInTheDocument();
    expect(within(current).getByText(/Clip 2 of 5 · 312.4 \/ 820.0 MB · 6.1 MB\/s/)).toBeInTheDocument();
    expect(within(current).getByText("38%")).toBeInTheDocument();
  });

  it("shows only a count for a stage that is between clips", async () => {
    const idle = stage("transcribing", { status: "running", fraction: 0.2, items_done: 1, items_total: 5 });
    const stages = detail().stages.map((s) => (s.key === "transcribing" ? idle : s));
    await show(job({ detail: detail({ stages }) }));
    const row = nth(within(screen.getByRole("list", { name: "Stages" })).getAllByRole("listitem"), 4);
    expect(within(row).getByText("1 of 5 clips done")).toBeInTheDocument();
    expect(within(row).queryByRole("progressbar")).not.toBeInTheDocument();
    expect(row).not.toHaveAttribute("aria-current");
  });

  it("says Estimating… instead of inventing a time", async () => {
    await show(job({ detail: detail({ eta_s: null }) }));
    expect(screen.getByText(/Estimating…/)).toBeInTheDocument();
    expect(screen.queryByText(/left/)).not.toBeInTheDocument();
  });

  it("lists the moments with links, reasons and statuses", async () => {
    await show(job());
    const items = within(screen.getByRole("list", { name: "Moments" })).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(within(nth(items, 0)).getByRole("link", { name: "Open clip" })).toHaveAttribute("href", "/clips/m1");
    expect(within(nth(items, 0)).getByText("Clip ready")).toBeInTheDocument();
    expect(within(nth(items, 1)).getByText("score 4: lacks context")).toBeInTheDocument();
    expect(within(nth(items, 1)).getByText("Rejected")).toBeInTheDocument();
    expect(within(nth(items, 2)).getByText("In progress")).toBeInTheDocument();
  });

  it("shows the job log and copies it", async () => {
    const writeText = vi.fn((text: string) => Promise.resolve(text));
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    await show(job());
    expect(await screen.findByText("Downloading section 02:14:30-02:16:10")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Copy log" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledOnce());
    const copied = writeText.mock.calls[0]?.[0] ?? "";
    expect(copied).toContain("Moment 47:09 rejected by AI");
    expect(screen.getByRole("checkbox", { name: "Follow" })).toBeChecked();
  });

  it("cancels the job", async () => {
    await show(job());
    fireEvent.click(screen.getByRole("button", { name: "Cancel job" }));
    await waitFor(() => expect(cancelled).toEqual(["j1"]));
  });
});

describe("JobPanel in other states", () => {
  it("waits for a queued job without stages", async () => {
    await show(job({ status: "queued", progress: 0, detail: null }));
    expect(screen.getByText("Waiting to start…")).toBeInTheDocument();
    expect(screen.getByText(/Estimating…/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel job" })).toBeInTheDocument();
  });

  it("names the failed stage and explains the error", async () => {
    const failed = detail({
      stages: [stage("metadata", DONE), stage("chat_replay", { status: "failed", error: "no chat replay available" })],
      current_stage: "chat_replay",
      eta_s: null,
    });
    await show(job({ status: "failed", error: "no chat replay available", detail: failed }));
    expect(screen.getByRole("alert")).toHaveTextContent("Failed during “Chat replay”: no chat replay available");
    expect(screen.queryByRole("button", { name: "Cancel job" })).not.toBeInTheDocument();
    expect(screen.queryByText(/Estimating…/)).not.toBeInTheDocument();
  });

  it("explains an interrupted job in plain words", async () => {
    const interrupted = detail({
      stages: [stage("downloading", { status: "failed", error: "interrupted" })],
      current_stage: "downloading",
    });
    await show(job({ status: "failed", error: "interrupted", detail: interrupted }));
    expect(screen.getByRole("alert")).toHaveTextContent("The app was restarted while this job was running.");
  });

  it("shows a cancelled job as cancelled, without a cancel button", async () => {
    await show(job({ status: "cancelled" }));
    expect(screen.getByText("You cancelled this job.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel job" })).not.toBeInTheDocument();
  });

  it("shows a finished job's result and skipped stages", async () => {
    const done = detail({
      stages: [stage("metadata", DONE), stage("rating", { status: "skipped" })],
      current_stage: null,
      eta_s: 0,
    });
    await show(job({ status: "succeeded", progress: 1, result_ref: "3 clips from 9 moments", detail: done }));
    expect(screen.getByText(/3 clips from 9 moments/)).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Stages" })).getAllByText("Skipped").length).toBeGreaterThan(0);
    expect(screen.queryByText(/left/)).not.toBeInTheDocument();
  });
});
