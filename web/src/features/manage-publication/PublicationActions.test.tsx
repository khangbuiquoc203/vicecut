import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { Publication } from "@/entities/publication";
import "@/shared/i18n";

import { PublicationActions } from "./PublicationActions";

const calls: string[] = [];
const server = setupServer(
  http.post(/\/api\/v1\/publications\/p1:(retry|release)$/, ({ request }) => {
    calls.push(new URL(request.url).pathname);
    return HttpResponse.json({ id: "p1", status: "queued" });
  }),
  http.post(/\/api\/v1\/publications\/p2:retry$/, () =>
    HttpResponse.json({ detail: "publication p2 is not failed", code: "invalid_transition" }, { status: 409 }),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => calls.splice(0));
afterAll(() => server.close());

function post(id: string, status: string): Publication {
  return {
    id,
    clip_id: "c1",
    account: "main",
    status,
    caption: "Caption",
    created_at: "2026-12-01T10:00:00Z",
    published_at: null,
    remote_ref: null,
    error: status === "failed" ? "upload failed" : null,
  };
}

function wrap(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

describe("PublicationActions", () => {
  it.each([
    ["failed", "Retry", ":retry"],
    ["held", "Post it", ":release"],
  ])("a %s post offers %s", async (status, label, suffix) => {
    wrap(<PublicationActions publication={post("p1", status)} />);
    fireEvent.click(screen.getByRole("button", { name: label }));
    await waitFor(() => expect(calls).toEqual([`/api/v1/publications/p1${suffix}`]));
  });

  it("offers nothing for a post that is waiting or published", () => {
    wrap(<PublicationActions publication={post("p1", "published")} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("shows the server's reason when it refuses", async () => {
    wrap(<PublicationActions publication={post("p2", "failed")} />);
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("publication p2 is not failed");
  });
});
