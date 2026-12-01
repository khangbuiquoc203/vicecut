import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import type { ClipDetail } from "@/entities/clip";
import { api } from "@/shared/api";
import "@/shared/i18n";

import { ClipCopyCard } from "./ClipCopyCard";

const CLIP: ClipDetail = {
  id: "m1", hook: "Pha cứu thua", channel_name: "Độ Test", status: "pending_review", viral_score: 8,
  duration_s: 45, layout: "facecam_stack", created_at: null, media_url: null, thumbnail_url: null, caption: "Caption cũ",
  hashtags: ["#gaming"], category: "funny", reason: "", video_id: "v", chat_score: null,
  window_start_s: null, window_end_s: null,
};

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const previews: string[] = [];
const server = setupServer(
  http.get(/\/api\/v1\/clips\/m1\/post-preview$/, () => {
    previews.push("m1");
    return HttpResponse.json({ caption: "Caption cũ\n#gaming #gta6 #fyp\n🎥 Nguồn: Độ Test" });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  vi.restoreAllMocks();
  previews.splice(0);
});
afterAll(() => server.close());

describe("ClipCopyCard", () => {
  it("saves the edited caption and hashtags", async () => {
    const patch = vi.spyOn(api, "PATCH").mockResolvedValue({
      data: { ...CLIP, caption: "Caption mới", hashtags: ["#vn"] },
      response: new Response(),
    });
    render(wrap(<ClipCopyCard clip={CLIP} />));
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Caption"), { target: { value: "Caption mới" } });
    fireEvent.change(screen.getByLabelText("Hashtags"), { target: { value: "vn" } });
    expect(screen.getByText("11/2200")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(screen.getByText("Caption updated.")).toBeInTheDocument());
    expect(patch).toHaveBeenCalledWith("/api/v1/clips/{clip_id}", {
      params: { path: { clip_id: "m1" } },
      body: { caption: "Caption mới", hashtags: ["#vn"] },
    });
  });

  it("cancels without saving and locks published clips", () => {
    const patch = vi.spyOn(api, "PATCH");
    const { rerender } = render(wrap(<ClipCopyCard clip={CLIP} />));
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByText("Caption cũ")).toBeInTheDocument();
    expect(patch).not.toHaveBeenCalled();
    rerender(wrap(<ClipCopyCard clip={{ ...CLIP, status: "published" }} />));
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
  });

  it("shows the whole post as it will go out and refreshes it after an edit", async () => {
    vi.spyOn(api, "PATCH").mockResolvedValue({ data: { ...CLIP, caption: "Mới" }, response: new Response() });
    render(wrap(<ClipCopyCard clip={CLIP} />));
    expect(await screen.findByText("Will be posted as")).toBeInTheDocument();
    expect(screen.getByText(/#gaming #gta6 #fyp/)).toBeInTheDocument();
    expect(previews).toEqual(["m1"]);
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(previews).toEqual(["m1", "m1"])); // the edit refreshed it
  });
});
