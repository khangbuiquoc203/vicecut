import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { Channel } from "@/entities/channel";
import "@/shared/i18n";

import { SuggestionActions } from "./SuggestionActions";

const calls: string[] = [];
const server = setupServer(
  http.post(/\/api\/v1\/channels\/c1:(follow|ignore|block)$/, ({ request }) => {
    calls.push(new URL(request.url).pathname);
    return HttpResponse.json({ id: "c1", status: "following", priority: 3 });
  }),
  http.post(/\/api\/v1\/channels\/c2:ignore$/, () =>
    HttpResponse.json({ detail: "cannot ignore a blocked channel", code: "invalid_transition" }, { status: 409 }),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => calls.splice(0));
afterAll(() => server.close());

function channel(id: string): Channel {
  return {
    id,
    channel_id: "UC1",
    handle: "@sock",
    name: "Sóc",
    status: "suggested",
    priority: 3,
    auto_discovered: true,
    added_at: "2026-11-22T10:00:00Z",
    note: "Live with 1,250 viewers",
    clips_7d: 0,
    avg_score: null,
  };
}

function renderActions(id: string) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <SuggestionActions channel={channel(id)} />
    </QueryClientProvider>,
  );
}

describe("SuggestionActions", () => {
  it.each([
    ["Follow", ":follow"],
    ["Not now", ":ignore"],
    ["Block", ":block"],
  ])("%s calls the matching endpoint", async (label, suffix) => {
    renderActions("c1");
    fireEvent.click(screen.getByRole("button", { name: label }));
    await waitFor(() => expect(calls).toEqual([`/api/v1/channels/c1${suffix}`]));
  });

  it("shows the server's reason when the change is refused", async () => {
    renderActions("c2");
    fireEvent.click(screen.getByRole("button", { name: "Not now" }));
    expect(await screen.findByText("cannot ignore a blocked channel")).toBeInTheDocument();
  });
});
