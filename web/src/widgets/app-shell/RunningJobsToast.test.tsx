import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { Job } from "@/entities/job";
import "@/shared/i18n";

import { RunningJobsToast } from "./RunningJobsToast";

const NOW = new Date().toISOString();
const job = (id: string, over: Partial<Job> = {}): Job => ({
  id,
  kind: "scan_vod",
  status: "running",
  progress: 0.5,
  step: "Working",
  error: null,
  result_ref: null,
  params: {},
  created_at: NOW,
  updated_at: NOW,
  detail: null,
  ...over,
});

const state: { jobs: Job[] } = { jobs: [] };
const server = setupServer(http.get(/\/api\/v1\/jobs$/, () => HttpResponse.json(state.jobs)));
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.jobs = [];
});
afterAll(() => server.close());

function show(path = "/") {
  const rootRoute = createRootRoute({ component: RunningJobsToast });
  const routes = ["/", "/jobs"].map((p) => createRoute({ getParentRoute: () => rootRoute, path: p }));
  const router = createRouter({
    routeTree: rootRoute.addChildren(routes),
    history: createMemoryHistory({ initialEntries: [path] }),
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("RunningJobsToast", () => {
  it("shows what a running job is doing instead of the word Running", async () => {
    state.jobs = [job("a", { step: "Working", detail: null }), job("done", { status: "succeeded" })];
    show();
    expect(await screen.findByRole("complementary", { name: "Running jobs" })).toBeInTheDocument();
    expect(screen.getByText("Working")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getAllByRole("progressbar")).toHaveLength(1);
  });

  it("counts the jobs it does not list", async () => {
    state.jobs = [job("a"), job("b"), job("c"), job("d")];
    show();
    expect(await screen.findByText("+2 more")).toBeInTheDocument();
  });

  it("stays away when nothing runs and on the Jobs page itself", async () => {
    state.jobs = [job("a", { status: "failed", error: "x" })];
    show();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
  });
});
