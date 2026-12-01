import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";

import { routeEvent } from "./realtime";

describe("routeEvent", () => {
  it("writes the engine state straight into the cache", () => {
    const client = new QueryClient();
    routeEvent(client, { name: "engine.state_changed", payload: { state: "running", detail: "" } });
    expect(client.getQueryData(["engine"])).toEqual({ state: "running", detail: "" });
  });

  it("invalidates jobs, clips, the dashboard, found videos and channels when a job finishes", () => {
    const client = new QueryClient();
    const invalidate = vi.spyOn(client, "invalidateQueries");
    routeEvent(client, { name: "job.finished", payload: { job_id: "1" } });
    const keys = invalidate.mock.calls.map(([filters]) => filters?.queryKey);
    expect(keys).toEqual([["jobs"], ["clips"], ["dashboard"], ["found-videos"], ["channels"]]);
  });

  it("refreshes only that job's log on job.log", () => {
    const client = new QueryClient();
    const invalidate = vi.spyOn(client, "invalidateQueries");
    routeEvent(client, { name: "job.log", payload: { job_id: "j7", message: "x" } });
    routeEvent(client, { name: "job.log", payload: { message: "no id" } });
    expect(invalidate.mock.calls.map(([filters]) => filters?.queryKey)).toEqual([["jobs", "log", "j7"]]);
  });
});
