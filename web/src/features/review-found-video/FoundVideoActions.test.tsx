import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { FoundVideo } from "@/entities/found-video";
import "@/shared/i18n";
import { InRouter } from "@/test/routing";

import { FoundVideoActions } from "./FoundVideoActions";
import { SearchVideosButton } from "./SearchVideosButton";

const calls: string[] = [];
const server = setupServer(
  http.post(/\/api\/v1\/videos\/found\/v1:scan$/, ({ request }) => {
    calls.push(new URL(request.url).pathname);
    return HttpResponse.json({ job_id: "j1" }, { status: 202 });
  }),
  http.post(/\/api\/v1\/videos\/found\/v1:dismiss$/, ({ request }) => {
    calls.push(new URL(request.url).pathname);
    return new HttpResponse(null, { status: 204 });
  }),
  http.post(/\/api\/v1\/videos\/found\/gone:scan$/, () =>
    HttpResponse.json({ detail: "no found video gone", code: "not_found" }, { status: 404 }),
  ),
  http.post(/\/api\/v1\/videos:search$/, () => HttpResponse.json({ job_id: "j2" }, { status: 202 })),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => calls.splice(0));
afterAll(() => server.close());

function video(id: string): FoundVideo {
  return {
    video_id: id,
    url: `https://www.youtube.com/watch?v=${id}`,
    title: "GTA 6 tập 1",
    channel_name: "Vice City Việt Nam",
    channel_handle: "@vicecityvn",
    duration_s: 3600,
    views: 1000,
    published_at: "2026-11-26T10:00:00Z",
    was_live: true,
    views_per_hour: 500,
    from_followed: false,
    status: "new",
  };
}

function wrap(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

describe("FoundVideoActions", () => {
  it.each([
    ["Scan", ":scan"],
    ["Dismiss", ":dismiss"],
  ])("%s calls the matching endpoint", async (label, suffix) => {
    wrap(<FoundVideoActions video={video("v1")} />);
    fireEvent.click(screen.getByRole("button", { name: label }));
    await waitFor(() => expect(calls).toEqual([`/api/v1/videos/found/v1${suffix}`]));
    await waitFor(() => expect(screen.getByRole("button", { name: label })).toBeEnabled());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("tells the page which job scans the video", async () => {
    const scanned: string[] = [];
    wrap(<FoundVideoActions video={video("v1")} onScanned={(v, jobId) => scanned.push(`${v.video_id}:${jobId}`)} />);
    fireEvent.click(screen.getByRole("button", { name: "Scan" }));
    await waitFor(() => expect(scanned).toEqual(["v1:j1"]));
  });

  it("shows the server's reason when it fails", async () => {
    wrap(<FoundVideoActions video={video("gone")} />);
    fireEvent.click(screen.getByRole("button", { name: "Scan" }));
    expect(await screen.findByText("no found video gone")).toBeInTheDocument();
  });
});

describe("SearchVideosButton", () => {
  it("starts a search and says where to follow it", async () => {
    wrap(
      <InRouter>
        <SearchVideosButton />
      </InRouter>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Search now" }));
    expect(await screen.findByText("Search started.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open job" })).toHaveAttribute("href", "/jobs?job=j2");
  });
});
