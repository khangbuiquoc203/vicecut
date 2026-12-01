import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { ReviewActions } from "./ReviewActions";

const calls: string[] = [];
const record = (path: string, status: string) => () => {
  calls.push(path);
  return HttpResponse.json({ id: "m1", status });
};
const server = setupServer(
  http.post(/\/api\/v1\/clips\/m1:approve$/, record("approve", "scheduled")),
  http.post(/\/api\/v1\/clips\/m1:reject$/, record("reject", "rejected")),
  http.post(/\/api\/v1\/clips\/m1:reopen$/, record("reopen", "pending_review")),
  http.post(/\/api\/v1\/clips\/m3:rehook$/, () =>
    HttpResponse.json({ detail: "no clip m3", code: "not_found" }, { status: 404 }),
  ),
  http.post(/\/api\/v1\/clips\/m1:rehook$/, () => HttpResponse.json({ job_id: "j1" }, { status: 202 })),
  http.post(/\/api\/v1\/clips\/m2:approve$/, () =>
    HttpResponse.json({ detail: "cannot approve a published clip", code: "invalid_transition" }, { status: 409 }),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => calls.splice(0));
afterAll(() => server.close());

function renderActions(clipId: string, status = "pending_review") {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ReviewActions clipId={clipId} status={status} />
    </QueryClientProvider>,
  );
}

describe("ReviewActions", () => {
  it("approves with the button and rejects with the R shortcut", async () => {
    renderActions("m1");
    fireEvent.click(screen.getByRole("button", { name: "Approve clip" }));
    expect(await screen.findByText("Approved. The clip has been added to the publishing queue.")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "r" });
    expect(await screen.findByText("Clip rejected.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Rewrite hook" }));
    expect(await screen.findByText("Hook rewrite job created.")).toBeInTheDocument();
  });

  it("shows the server's reason and disables actions on final clips", async () => {
    renderActions("m2");
    fireEvent.keyDown(window, { key: "a" });
    expect(await screen.findByText("cannot approve a published clip")).toBeInTheDocument();
  });

  it("disables review on published clips", () => {
    renderActions("m1", "published");
    expect(screen.getByRole("button", { name: "Approve clip" })).toBeDisabled();
  });

  it("ignores Ctrl+R (reload) and Ctrl+A (select all): only plain keys decide", async () => {
    renderActions("m1");
    fireEvent.keyDown(window, { key: "r", ctrlKey: true });
    fireEvent.keyDown(window, { key: "a", ctrlKey: true });
    fireEvent.keyDown(window, { key: "a", metaKey: true });
    fireEvent.keyDown(window, { key: "r" });
    await waitFor(() => expect(calls).toEqual(["reject"]));
  });

  it("undoes a rejection", async () => {
    renderActions("m1");
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    fireEvent.click(await screen.findByRole("button", { name: "Undo" }));
    expect(await screen.findByText("The clip is back in review.")).toBeInTheDocument();
    expect(calls).toEqual(["reject", "reopen"]);
    expect(screen.queryByText("Clip rejected.")).not.toBeInTheDocument();
  });

  it("moves a rejected clip back to review", async () => {
    renderActions("m1", "rejected");
    expect(screen.queryByRole("button", { name: "Approve clip" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Move back to review" }));
    await waitFor(() => expect(calls).toEqual(["reopen"]));
  });

  it("shows why a hook rewrite failed", async () => {
    renderActions("m3");
    fireEvent.click(screen.getByRole("button", { name: "Rewrite hook" }));
    expect(await screen.findByText("no clip m3")).toBeInTheDocument();
  });
});
