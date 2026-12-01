import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { HealthReport } from "@/entities/health";
import "@/shared/i18n";

import { HealthPanel } from "./HealthPanel";
import { HealthSection } from "./HealthSection";

const REPORT: HealthReport = {
  checked_at: "2026-11-22T10:00:00Z",
  overall: "blocker",
  can_start: false,
  results: [
    { id: "ffmpeg", title: "ffmpeg (6+)", severity: "blocker", passed: false, state: "blocker", detail: "ffmpeg was not found", fix_hint: "Run: winget install Gyan.FFmpeg" },
    { id: "font", title: "Vietnamese subtitle font", severity: "warning", passed: true, state: "ok", detail: "font files found", fix_hint: "" },
  ],
};
const EMPTY: HealthReport = { checked_at: null, overall: null, can_start: true, results: [] };

const state = { report: EMPTY, runs: 0 };
const server = setupServer(
  http.get(/\/api\/v1\/health$/, () => HttpResponse.json(state.report)),
  http.post(/\/api\/v1\/health:run$/, () => {
    state.runs += 1;
    state.report = REPORT;
    return HttpResponse.json({ job_id: "h1" }, { status: 202 });
  }),
  http.get(/\/api\/v1\/jobs\/h1$/, () =>
    HttpResponse.json({ id: "h1", kind: "health_check", status: "succeeded", progress: 1, step: "", error: null, result_ref: "1 thing(s) need attention", params: {}, created_at: "2026-11-22T10:00:00Z", updated_at: "2026-11-22T10:00:00Z" }),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.report = EMPTY;
  state.runs = 0;
});
afterAll(() => server.close());

function wrap(children: ReactNode) {
  return <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>;
}

describe("HealthPanel", () => {
  const idle = { running: false, progress: 0, step: "", error: "", onRun: () => undefined };

  it("shows each check with its verdict, detail and fix", () => {
    render(<HealthPanel report={REPORT} {...idle} />);
    expect(screen.getByText("ffmpeg (6+)")).toBeInTheDocument();
    expect(screen.getByText("Blocking")).toBeInTheDocument();
    expect(screen.getByText("ffmpeg was not found")).toBeInTheDocument();
    expect(screen.getByText(/winget install Gyan.FFmpeg/)).toBeInTheDocument();
    expect(screen.getByText("OK")).toBeInTheDocument();
    expect(screen.getByText(/Something blocks ViceCut/)).toBeInTheDocument();
  });

  it("shows progress while running and the reason when it fails", () => {
    render(<HealthPanel report={EMPTY} {...idle} running progress={0.5} step="Checking ffmpeg" error="boom" />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "50");
    expect(screen.getByText(/Checking ffmpeg/)).toBeInTheDocument();
    expect(screen.getByText("boom")).toBeInTheDocument();
    expect(screen.getByText("Not checked yet.")).toBeInTheDocument();
  });

  it("asks to check again", () => {
    let runs = 0;
    render(<HealthPanel report={REPORT} {...idle} onRun={() => (runs += 1)} />);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    expect(runs).toBe(1);
  });
});

describe("HealthSection", () => {
  it("runs the checks by itself the first time and then shows the report", async () => {
    render(wrap(<HealthSection />));
    expect(await screen.findByText("ffmpeg was not found", undefined, { timeout: 4000 })).toBeInTheDocument();
    expect(state.runs).toBe(1);
  });

  it("does not run by itself when a report already exists, but can on request", async () => {
    state.report = REPORT;
    render(wrap(<HealthSection />));
    expect(await screen.findByText("ffmpeg was not found")).toBeInTheDocument();
    expect(state.runs).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    await waitFor(() => expect(state.runs).toBe(1));
  });
});
