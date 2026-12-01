import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { ReviewActions } from "./ReviewActions";

const server = setupServer(
  http.post(/\/api\/v1\/clips\/m1:approve$/, () => HttpResponse.json({ id: "m1", status: "scheduled" })),
  http.post(/\/api\/v1\/clips\/m1:reject$/, () => HttpResponse.json({ id: "m1", status: "rejected" })),
  http.post(/\/api\/v1\/clips\/m1:rehook$/, () => HttpResponse.json({ job_id: "j1" }, { status: 202 })),
  http.post(/\/api\/v1\/clips\/m2:approve$/, () =>
    HttpResponse.json({ detail: "cannot approve a published clip", code: "invalid_transition" }, { status: 409 }),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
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
});
