import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import "@/shared/i18n";

import { SetupPage } from "./SetupPage";

const STEPS = ["welcome", "system", "models", "publishing", "streamers", "test_run"];
const navigate = vi.fn();
vi.mock("@tanstack/react-router", () => ({
  useNavigate: () => navigate,
  Link: ({ children }: { children: React.ReactNode }) => <a href="/">{children}</a>,
}));

const state: { step: string; completed: boolean; canStart: boolean; calls: string[] } = {
  step: "welcome",
  completed: false,
  canStart: true,
  calls: [],
};
const body = () => ({ completed: state.completed, step: state.step, steps: STEPS });

const server = setupServer(
  http.get(/\/api\/v1\/setup$/, () => HttpResponse.json(body())),
  http.put(/\/api\/v1\/setup$/, async ({ request }) => {
    const payload: unknown = await request.json();
    state.step = typeof payload === "object" && payload !== null ? String(Reflect.get(payload, "step")) : state.step;
    state.calls.push(`step:${state.step}`);
    return HttpResponse.json(body());
  }),
  http.post(/\/api\/v1\/setup:complete$/, () => {
    state.completed = true;
    state.calls.push("complete");
    return HttpResponse.json(body());
  }),
  http.post(/\/api\/v1\/setup:reopen$/, () => {
    state.completed = false;
    state.step = "welcome";
    state.calls.push("reopen");
    return HttpResponse.json(body());
  }),
  http.get(/\/api\/v1\/jobs$/, () => HttpResponse.json([])),
  http.get(/\/api\/v1\/clips$/, () => HttpResponse.json({ items: [], next_cursor: null })),
  http.get(/\/api\/v1\/health$/, () => HttpResponse.json({ checked_at: "2026-11-22T10:00:00Z", overall: state.canStart ? "ok" : "blocker", can_start: state.canStart, results: [] })),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  Object.assign(state, { step: "welcome", completed: false, canStart: true, calls: [] });
  navigate.mockClear();
});
afterAll(() => server.close());

function show() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
      <SetupPage />
    </QueryClientProvider>,
  );
}

describe("SetupPage", () => {
  it("starts at the welcome step, moves forward and back, and remembers it on the server", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Welcome" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Back" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Get started" }));
    expect(await screen.findByRole("heading", { level: 1, name: "System check" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Welcome" })).toBeInTheDocument();
    expect(state.calls).toEqual(["step:system", "step:welcome"]);
  });

  it("will not leave the system check while something blocks", async () => {
    state.step = "system";
    state.canStart = false;
    show();
    expect(await screen.findByText(/Fix the blocking items above/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
  });

  it("finishes on the last step and goes to the dashboard", async () => {
    state.step = "test_run";
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Finish setup" }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith({ to: "/" }));
    expect(state.calls).toEqual(["complete"]);
  });

  it("can be skipped from any step", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Skip setup" }));
    await waitFor(() => expect(state.calls).toEqual(["complete"]));
  });

  it("offers to run it again once finished", async () => {
    state.completed = true;
    show();
    expect(await screen.findByText(/Setup is finished/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Run setup again" }));
    await waitFor(() => expect(state.calls).toEqual(["reopen"]));
  });

  it("says why finishing failed", async () => {
    server.use(http.post(/\/api\/v1\/setup:complete$/, () => HttpResponse.json({ detail: "database is locked", code: "internal" }, { status: 500 })));
    state.step = "test_run";
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Finish setup" }));
    expect(await screen.findByText("database is locked")).toBeInTheDocument();
    expect(navigate).not.toHaveBeenCalled();
  });
});
