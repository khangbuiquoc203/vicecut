import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import "@/shared/i18n";

import { isFinished, useTrackedJob } from "./useTrackedJob";

const polls: { status: string; progress: number; error: string | null }[] = [];

function job(status: string, progress: number, error: string | null = null) {
  return { id: "j1", kind: "pull_model", status, progress, step: "pulling", error, result_ref: null, params: {}, created_at: "2026-11-22T10:00:00Z", updated_at: "2026-11-22T10:00:00Z" };
}

const server = setupServer(
  http.get(/\/api\/v1\/jobs\/j1$/, () => {
    const next = polls.length > 1 ? polls.shift() : polls[0];
    return HttpResponse.json(job(next?.status ?? "queued", next?.progress ?? 0, next?.error ?? null));
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => polls.splice(0));
afterAll(() => server.close());

function wrapper({ children }: { children: ReactNode }) {
  return <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>{children}</QueryClientProvider>;
}

describe("isFinished", () => {
  it("knows the end states", () => {
    expect(["succeeded", "failed", "cancelled"].every(isFinished)).toBe(true);
    expect(["queued", "running"].some(isFinished)).toBe(false);
  });
});

describe("useTrackedJob", () => {
  it("follows a job to the end and reports it once", async () => {
    polls.push({ status: "running", progress: 0.4, error: null }, { status: "succeeded", progress: 1, error: null });
    const finished = vi.fn();
    const { result } = renderHook(() => useTrackedJob(() => Promise.resolve({ job_id: "j1" }), finished), { wrapper });
    expect(result.current.running).toBe(false);
    act(() => result.current.start());
    await waitFor(() => expect(result.current.running).toBe(true));
    await waitFor(() => expect(result.current.finished?.status).toBe("succeeded"), { timeout: 4000 });
    expect(result.current.running).toBe(false);
    expect(result.current.progress).toBe(1);
    expect(finished).toHaveBeenCalledTimes(1);
  });

  it("explains a failed job", async () => {
    polls.push({ status: "failed", progress: 0.2, error: "disk full" });
    const { result } = renderHook(() => useTrackedJob(() => Promise.resolve({ job_id: "j1" })), { wrapper });
    act(() => result.current.start());
    await waitFor(() => expect(result.current.error).toBe("disk full"), { timeout: 4000 });
    expect(result.current.running).toBe(false);
  });

  it("explains a job that could not even start", async () => {
    const { result } = renderHook(() => useTrackedJob(() => Promise.reject(new Error("server is down"))), { wrapper });
    act(() => result.current.start());
    await waitFor(() => expect(result.current.error).toBe("server is down"));
    expect(result.current.running).toBe(false);
  });
});
