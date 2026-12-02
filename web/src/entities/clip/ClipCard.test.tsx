import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import "@/shared/i18n";

import type { Clip } from "./api";
import { ClipCard } from "./ClipCard";
import type { ClipTab } from "./status";

const CLIP: Clip = {
  id: "m1", hook: "Pha cứu thua =)))", channel_name: "Anh Ba Gaming", status: "pending_review", viral_score: 7,
  duration_s: 34, layout: "blur", created_at: null, media_url: "/m.mp4", thumbnail_url: "/api/v1/clips/m1/versions/1/thumbnail",
};

async function show(clip: Clip, tab?: ClipTab) {
  const rootRoute = createRootRoute();
  const route = createRoute({ getParentRoute: () => rootRoute, path: "/", component: () => <ClipCard clip={clip} tab={tab} /> });
  const detail = createRoute({ getParentRoute: () => rootRoute, path: "/clips/$clipId", component: () => <p>detail</p> });
  const router = createRouter({ routeTree: rootRoute.addChildren([route, detail]), history: createMemoryHistory({ initialEntries: ["/"] }) });
  const { container } = render(<RouterProvider router={router} />);
  await screen.findByText("Pha cứu thua =)))");
  return container;
}

describe("ClipCard", () => {
  it("shows the clip's still, loaded lazily, with its length, score and status", async () => {
    const container = await show(CLIP);
    const still = container.querySelector("img");
    expect(still).toHaveAttribute("src", CLIP.thumbnail_url);
    expect(still).toHaveAttribute("loading", "lazy");
    expect(container.querySelector("video")).toBeNull(); // no video is loaded for a card
    expect(screen.getByText("0:34")).toBeInTheDocument();
    expect(screen.getByText("AI score 7/10")).toBeInTheDocument();
    expect(screen.getByText("Awaiting review")).toBeInTheDocument();
  });

  it("leaves the status out on a tab that only lists that status", async () => {
    await show(CLIP, "pending");
    expect(screen.queryByText("Awaiting review")).not.toBeInTheDocument();
    expect(screen.getByText("AI score 7/10")).toBeInTheDocument();
  });

  it("keeps the status on a tab where statuses mix", async () => {
    await show({ ...CLIP, status: "rejected_auto" }, "rejected");
    expect(screen.getByText("Auto-rejected")).toBeInTheDocument();
  });

  it("drops a still that cannot be made", async () => {
    const container = await show(CLIP);
    const still = container.querySelector("img");
    if (still) fireEvent.error(still);
    expect(container.querySelector("img")).toBeNull();
  });

  it("has no still without a video", async () => {
    const container = await show({ ...CLIP, media_url: null, thumbnail_url: null });
    expect(container.querySelector("img")).toBeNull();
  });
});
