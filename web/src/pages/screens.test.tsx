import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { AccountsPage } from "./accounts";
import { DiscoverPage } from "./discover";
import { LivePage } from "./live";

const state: { sessions: unknown[]; channels: unknown[]; accounts: unknown[]; engine: string } = {
  sessions: [],
  channels: [],
  accounts: [],
  engine: "running",
};

const server = setupServer(
  http.get(/\/api\/v1\/sessions$/, () => HttpResponse.json(state.sessions)),
  http.get(/\/api\/v1\/channels$/, () => HttpResponse.json(state.channels)),
  http.get(/\/api\/v1\/accounts$/, () => HttpResponse.json(state.accounts)),
  http.get(/\/api\/v1\/engine$/, () => HttpResponse.json({ state: state.engine, detail: "" })),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.sessions = [];
  state.channels = [];
  state.accounts = [];
  state.engine = "running";
});
afterAll(() => server.close());

function show(page: ReactNode) {
  render(<QueryClientProvider client={new QueryClient()}>{page}</QueryClientProvider>);
}

describe("LivePage", () => {
  it("lists recording sessions with viewers, time and moments", async () => {
    state.sessions = [
      {
        video_id: "v1",
        channel_name: "Mèo Lười Gaming",
        title: "Hôm nay leo rank",
        url: "https://www.youtube.com/watch?v=v1",
        viewers: 2400,
        auto_discovered: false,
        started_at: new Date().toISOString(),
        moments: 3,
        buffer_bytes: 310_000_000,
        chat_per_min: 87.4,
      },
    ];
    show(<LivePage />);
    expect(await screen.findByText("Mèo Lười Gaming")).toBeInTheDocument();
    expect(screen.getByText("Hôm nay leo rank")).toBeInTheDocument();
    expect(screen.getByText("2,400")).toBeInTheDocument();
    expect(screen.getByText("310.0 MB")).toBeInTheDocument();
    expect(screen.getByText("87")).toBeInTheDocument();
    expect(screen.getByText("Followed")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open on YouTube/ })).toHaveAttribute("href", "https://www.youtube.com/watch?v=v1");
  });

  it("explains an empty page differently when the engine is stopped", async () => {
    state.engine = "stopped";
    show(<LivePage />);
    expect(await screen.findByText(/engine is stopped/)).toBeInTheDocument();
  });

  it("says the engine is checking when it is running", async () => {
    show(<LivePage />);
    expect(await screen.findByText(/Nothing is live right now/)).toBeInTheDocument();
  });
});

describe("DiscoverPage", () => {
  it("shows each suggestion with the reason and the three decisions", async () => {
    state.channels = [
      {
        id: "c1",
        channel_id: "UCabc",
        handle: "@sock",
        name: "Sóc Nâu Plays",
        status: "suggested",
        priority: 3,
        auto_discovered: true,
        added_at: "2026-11-22T10:00:00Z",
        note: "Live with 1,250 viewers: Đêm khuya",
        clips_7d: 0,
        avg_score: null,
      },
    ];
    show(<DiscoverPage />);
    expect(await screen.findByText("Sóc Nâu Plays")).toBeInTheDocument();
    expect(screen.getByText("Live with 1,250 viewers: Đêm khuya")).toBeInTheDocument();
    for (const name of ["Follow", "Not now", "Block"]) expect(screen.getByRole("button", { name })).toBeInTheDocument();
  });

  it("has a friendly empty state", async () => {
    show(<DiscoverPage />);
    expect(await screen.findByText(/No suggestions yet/)).toBeInTheDocument();
  });
});

describe("AccountsPage", () => {
  it("shows the sign-in command only for accounts that need it", async () => {
    state.accounts = [
      { id: "a1", name: "main", method: "browser", status: "connected", created_at: "2026-11-22T10:00:00Z" },
      { id: "a2", name: "api", method: "official", status: "needs_login", created_at: "2026-11-22T10:00:00Z" },
    ];
    show(<AccountsPage />);
    expect(await screen.findByText("Signed in")).toBeInTheDocument();
    expect(screen.getByText("Needs sign-in")).toBeInTheDocument();
    expect(screen.getByText("vicecut tiktok-auth api")).toBeInTheDocument();
    expect(screen.queryByText("vicecut tiktok-login main")).not.toBeInTheDocument();
    expect(screen.getByText(/Dry run/)).toBeInTheDocument();
  });

  it("invites the user to add the first account", async () => {
    show(<AccountsPage />);
    expect(await screen.findByText(/No account yet/)).toBeInTheDocument();
  });
});
