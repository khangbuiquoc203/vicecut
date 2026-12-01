import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Channel } from "@/entities/channel";
import { api } from "@/shared/api";
import "@/shared/i18n";

import { ChannelActions } from "./ChannelActions";
import { PrioritySelect } from "./PrioritySelect";

const CHANNEL: Channel = {
  id: "c1", channel_id: "@meo", handle: "@meo", name: "Mèo Lười", status: "following", priority: 3,
  auto_discovered: false, added_at: "2026-11-21T12:00:00+00:00", note: "", clips_7d: 2, avg_score: 7.5,
};
const STATE = { data: { id: "c1", status: "paused", priority: 3 }, response: new Response() };

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

afterEach(() => vi.restoreAllMocks());

describe("ChannelActions", () => {
  it("pauses, resumes and blocks through the matching endpoint", async () => {
    const post = vi.spyOn(api, "POST").mockResolvedValue(STATE);
    const { rerender } = render(wrap(<ChannelActions channel={CHANNEL} />));
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/api/v1/channels/{channel_id}:pause", { params: { path: { channel_id: "c1" } } }));
    rerender(wrap(<ChannelActions channel={{ ...CHANNEL, status: "paused" }} />));
    fireEvent.click(screen.getByRole("button", { name: "Resume" }));
    await waitFor(() => expect(post).toHaveBeenLastCalledWith("/api/v1/channels/{channel_id}:follow", expect.anything()));
    fireEvent.click(screen.getByRole("button", { name: "Block" }));
    await waitFor(() => expect(post).toHaveBeenLastCalledWith("/api/v1/channels/{channel_id}:block", expect.anything()));
    rerender(wrap(<ChannelActions channel={{ ...CHANNEL, status: "blocked" }} />));
    expect(screen.getByRole("button", { name: "Unblock" })).toBeInTheDocument();
  });

  it("removes only after confirmation", async () => {
    const del = vi.spyOn(api, "DELETE").mockResolvedValue({ data: undefined, response: new Response(null, { status: 204 }) });
    render(wrap(<ChannelActions channel={CHANNEL} />));
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(del).not.toHaveBeenCalled();
    expect(screen.getByText("Remove Mèo Lười?")).toBeInTheDocument();
    const buttons = screen.getAllByRole("button", { name: "Remove" });
    const confirm = buttons[buttons.length - 1];
    if (confirm === undefined) throw new Error("no confirm button");
    fireEvent.click(confirm);
    await waitFor(() => expect(del).toHaveBeenCalledWith("/api/v1/channels/{channel_id}", { params: { path: { channel_id: "c1" } } }));
  });

  it("changes the priority", async () => {
    const patch = vi.spyOn(api, "PATCH").mockResolvedValue(STATE);
    render(wrap(<PrioritySelect channel={CHANNEL} />));
    fireEvent.change(screen.getByLabelText("Priority of Mèo Lười"), { target: { value: "5" } });
    await waitFor(() =>
      expect(patch).toHaveBeenCalledWith("/api/v1/channels/{channel_id}", { params: { path: { channel_id: "c1" } }, body: { priority: 5 } }),
    );
  });

  it("says why a removal failed, inside the dialog", async () => {
    vi.spyOn(api, "DELETE").mockResolvedValue({
      data: undefined,
      response: new Response(null, { status: 409, statusText: "channel c1 is in use" }),
    });
    render(wrap(<ChannelActions channel={CHANNEL} />));
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Remove" }));
    expect(await within(screen.getByRole("dialog")).findByText("channel c1 is in use")).toBeInTheDocument();
  });
});
