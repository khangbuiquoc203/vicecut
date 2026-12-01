import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { ScanVodDialog } from "./ScanVodDialog";

const bodies: unknown[] = [];
const server = setupServer(
  http.post("*/api/v1/scans", async ({ request }) => {
    bodies.push(await request.json());
    return HttpResponse.json({ job_id: "j1" }, { status: 202 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterAll(() => server.close());

describe("ScanVodDialog", () => {
  it("creates a scan job from the link and clip count", async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
        <ScanVodDialog />
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Scan a video" }));
    fireEvent.change(screen.getByLabelText("YouTube link"), { target: { value: " https://www.youtube.com/watch?v=abc " } });
    fireEvent.change(screen.getByLabelText("Clips"), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scan" }));
    expect(await screen.findByText("Scan job created. Follow its progress on the Jobs page.")).toBeInTheDocument();
    expect(bodies).toEqual([{ url: "https://www.youtube.com/watch?v=abc", max_clips: 5 }]);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("leaves the clip count to the clips-per-hour setting when it is empty", async () => {
    bodies.length = 0;
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
        <ScanVodDialog />
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Scan a video" }));
    expect(screen.getByLabelText("Clips")).toHaveAttribute("placeholder", "Auto: clips per hour of video");
    fireEvent.change(screen.getByLabelText("YouTube link"), { target: { value: "https://youtu.be/abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Start scan" }));
    await waitFor(() => expect(bodies).toEqual([{ url: "https://youtu.be/abc", max_clips: null }]));
  });
});
