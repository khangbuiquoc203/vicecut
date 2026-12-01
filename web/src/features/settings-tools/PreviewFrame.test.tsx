import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import "@/shared/i18n";

import { PreviewFrame } from "./PreviewFrame";

let status = 200;
const server = setupServer(
  http.post("*/api/v1/settings/render:preview", () =>
    status === 200
      ? new HttpResponse(new Uint8Array([137, 80, 78, 71]), { headers: { "Content-Type": "image/png" } })
      : new HttpResponse(null, { status, statusText: "Bad Gateway" }),
  ),
);
beforeAll(() => {
  server.listen({ onUnhandledRequest: "error" });
  URL.createObjectURL = vi.fn(() => "blob:preview");
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

function renderPreview() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <PreviewFrame draft={{ render: { uppercase: true } }} />
    </QueryClientProvider>,
  );
}

describe("PreviewFrame", () => {
  it("shows the rendered frame", async () => {
    renderPreview();
    fireEvent.click(screen.getByRole("button", { name: "Preview frame" }));
    expect(await screen.findByRole("img", { name: "Preview of the subtitle and hook style" })).toHaveAttribute("src", "blob:preview");
  });

  it("explains a failed render", async () => {
    status = 502;
    renderPreview();
    fireEvent.click(screen.getByRole("button", { name: "Preview frame" }));
    expect(await screen.findByText(/Could not render the preview/)).toBeInTheDocument();
  });
});
