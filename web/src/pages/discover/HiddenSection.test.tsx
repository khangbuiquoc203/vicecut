import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { HiddenSection } from "./HiddenSection";

const state: { dismissed: boolean; calls: string[] } = { dismissed: true, calls: [] };
const VIDEO = {
  video_id: "v1", url: "https://www.youtube.com/watch?v=v1", title: "GTA 6 tập 1", channel_name: "Vice City VN",
  channel_handle: "@vc", duration_s: 3600, views: 10, published_at: "2026-11-30T10:00:00Z", was_live: true,
  views_per_hour: 1, from_followed: false,
};
const CHANNEL = {
  id: "c1", channel_id: "@meo", handle: "@meo", name: "Mèo Lười", status: "ignored", priority: 3,
  auto_discovered: true, added_at: "2026-11-21T12:00:00+00:00", note: "", clips_7d: 0, avg_score: null,
};
const server = setupServer(
  http.get(/\/api\/v1\/videos\/found$/, ({ request }) => {
    const status = new URL(request.url).searchParams.get("status");
    if (status === "sign_in_required") return HttpResponse.json([{ ...VIDEO, video_id: "v2", title: "GTA 6 18+", status }]);
    return HttpResponse.json(state.dismissed ? [{ ...VIDEO, status: "dismissed" }] : []);
  }),
  http.get(/\/api\/v1\/channels$/, () => HttpResponse.json([CHANNEL])),
  http.post(/\/api\/v1\/videos\/found\/v1:restore$/, () => {
    state.calls.push("restore v1");
    state.dismissed = false;
    return new HttpResponse(null, { status: 204 });
  }),
  http.post(/\/api\/v1\/channels\/c1:follow$/, () => {
    state.calls.push("follow c1");
    return HttpResponse.json({ id: "c1", status: "following", priority: 3 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => Object.assign(state, { dismissed: true, calls: [] }));
afterAll(() => server.close());

describe("HiddenSection", () => {
  it("lists what was put aside, folded, and brings it back", async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
        <HiddenSection />
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Show 3 hidden items" }));
    expect(screen.getByText(/YouTube asks for a sign-in: not scanned again on its own/)).toBeInTheDocument();
    const restoreDismissed = screen.getAllByRole("button", { name: "Restore" }).at(-1); // sign-in videos come first
    if (!restoreDismissed) throw new Error("no Restore button");
    fireEvent.click(restoreDismissed);
    fireEvent.click(screen.getByRole("button", { name: "Follow" }));
    await waitFor(() => expect(state.calls.sort()).toEqual(["follow c1", "restore v1"]));
    await waitFor(() => expect(screen.queryByText("GTA 6 tập 1")).not.toBeInTheDocument());
  });
});
