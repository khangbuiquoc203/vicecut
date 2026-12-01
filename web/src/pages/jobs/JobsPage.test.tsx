import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { Job } from "@/entities/job";
import "@/shared/i18n";

import { JobsPage } from "./JobsPage";

const NOW = new Date().toISOString();
const base: Job = {
  id: "a",
  kind: "scan_vod",
  status: "succeeded",
  progress: 1,
  step: "",
  error: null,
  result_ref: "3 clips from 9 moments",
  params: {},
  created_at: NOW,
  updated_at: NOW,
  detail: null,
};
const running: Job = {
  ...base,
  id: "b",
  kind: "rehook_clip",
  status: "running",
  progress: 0.4,
  result_ref: null,
  step: "Rendering",
  detail: {
    stages: [
      { key: "hook", status: "done", weight: 2, fraction: 1, detail: "", items_done: 0, items_total: null, metrics: {}, error: null },
      {
        key: "rendering",
        status: "running",
        weight: 6,
        fraction: 0.2,
        detail: "Rendering the clip with the new hook",
        items_done: 0,
        items_total: null,
        metrics: { seconds_done: 9, seconds_total: 45, speed_x: 2.4 },
        error: null,
      },
    ],
    current_stage: "rendering",
    overall: 0.4,
    eta_s: null,
    started_at: NOW,
    updated_at: NOW,
    items: [],
  },
};

const state: { jobs: Job[] } = { jobs: [] };
const server = setupServer(
  http.get(/\/api\/v1\/jobs$/, () => HttpResponse.json(state.jobs)),
  http.get(/\/api\/v1\/jobs\/[abc]\/events$/, () => HttpResponse.json([])),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.jobs = [];
});
afterAll(() => server.close());

function show(at = "/") {
  const rootRoute = createRootRoute();
  const route = createRoute({ getParentRoute: () => rootRoute, path: "/", component: JobsPage });
  const router = createRouter({
    routeTree: rootRoute.addChildren([route]),
    history: createMemoryHistory({ initialEntries: [at] }),
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("JobsPage", () => {
  it("says so when there are no jobs", async () => {
    show();
    expect(await screen.findByText("No jobs yet.")).toBeInTheDocument();
  });

  it("puts what the running job is doing in its row and opens its panel by default", async () => {
    state.jobs = [base, running];
    show();
    const panel = await screen.findByRole("region", { name: "Details of Rewrite hook" });
    expect(within(panel).getByText("Rendering the clip with the new hook")).toBeInTheDocument();
    expect(within(panel).getByText(/9:00|09 of video|00:09 \/ 00:45 of video/)).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Jobs" });
    expect(within(list).getByText(/40% · Rendering the clip with the new hook/)).toBeInTheDocument();
    expect(within(list).getByText("3 clips from 9 moments")).toBeInTheDocument();
  });

  it("switches the panel to the job you pick and names the video it scans", async () => {
    state.jobs = [{ ...base, params: { url: "https://youtu.be/abcdefghijk", title: "GTA VI #6" } }, running];
    show();
    await screen.findByRole("region", { name: "Details of Rewrite hook" });
    const pick = within(screen.getByRole("list", { name: "Jobs" })).getByRole("button", { name: /Scan video · GTA VI #6/ });
    fireEvent.click(pick);
    const panel = await screen.findByRole("region", { name: "Details of Scan video" });
    expect(within(panel).getByText("GTA VI #6")).toBeInTheDocument();
    expect(pick).toHaveAttribute("aria-pressed", "true");
  });

  it("shows the clip jobs first and the searches and checks under All jobs", async () => {
    state.jobs = [base, { ...base, id: "c", kind: "find_videos", result_ref: "4 new videos" }];
    show();
    const list = await screen.findByRole("list", { name: "Jobs" });
    expect(within(list).queryByText("4 new videos")).not.toBeInTheDocument();
    fireEvent.mouseDown(screen.getByRole("tab", { name: "All jobs" }));
    expect(await within(screen.getByRole("list", { name: "Jobs" })).findByText("4 new videos")).toBeInTheDocument();
  });

  it("opens the job an Open job link names, even a search", async () => {
    state.jobs = [running, { ...base, id: "c", kind: "find_videos", result_ref: "4 new videos" }];
    show("/?job=c");
    expect(await screen.findByRole("region", { name: "Details of Find GTA VI videos" })).toBeInTheDocument();
  });

  it("shows older jobs on request", async () => {
    const limits: string[] = [];
    server.use(
      http.get(/\/api\/v1\/jobs$/, ({ request }) => {
        const limit = new URL(request.url).searchParams.get("limit") ?? "";
        limits.push(limit);
        return HttpResponse.json(Array.from({ length: Number(limit) }, (_, i) => ({ ...base, id: `a${i}` })));
      }),
      http.get(/\/api\/v1\/jobs\/a\d+\/events$/, () => HttpResponse.json([])),
    );
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Show older jobs" }));
    await waitFor(() => expect(limits).toEqual(["50", "100"]));
  });
});
