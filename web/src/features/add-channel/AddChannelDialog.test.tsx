import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "@/shared/api";
import "@/shared/i18n";

import { AddChannelDialog } from "./AddChannelDialog";

function renderDialog() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <AddChannelDialog />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("AddChannelDialog", () => {
  it("follows the channel and closes", async () => {
    const post = vi.spyOn(api, "POST").mockResolvedValue({
      data: { id: "c9", status: "following", priority: 3 },
      response: new Response(null, { status: 201 }),
    });
    renderDialog();
    fireEvent.click(screen.getByRole("button", { name: "Add streamer" }));
    fireEvent.change(screen.getByLabelText("Channel link or @handle"), { target: { value: " @meo " } });
    fireEvent.click(screen.getByRole("button", { name: "Follow" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(post).toHaveBeenCalledWith("/api/v1/channels", { body: { ref: "@meo", name: "" } });
  });

  it("shows the server's reason when the channel is refused", async () => {
    vi.spyOn(api, "POST").mockResolvedValue({
      error: { detail: "@meo is already in your list", code: "invalid_request" },
      response: new Response(null, { status: 422 }),
    });
    renderDialog();
    fireEvent.click(screen.getByRole("button", { name: "Add streamer" }));
    fireEvent.change(screen.getByLabelText("Channel link or @handle"), { target: { value: "@meo" } });
    fireEvent.click(screen.getByRole("button", { name: "Follow" }));
    expect(await screen.findByText("@meo is already in your list")).toBeInTheDocument();
  });
});
