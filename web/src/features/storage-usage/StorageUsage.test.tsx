import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { StorageUsage } from "./StorageUsage";

const GB = 1024 ** 3;
const state = { used: 51.5 * GB, cleans: 0 };
const server = setupServer(
  http.get(/\/api\/v1\/storage$/, () =>
    HttpResponse.json({
      used_bytes: state.used,
      limit_bytes: 50 * GB,
      keep_days: 30,
      over_limit: state.used > 50 * GB,
      freeable_bytes: 3 * GB,
      parts: [
        { name: "clips", bytes: 10 * GB },
        { name: "footage", bytes: state.used - 10 * GB },
      ],
    }),
  ),
  http.post(/\/api\/v1\/storage:clean$/, () => {
    state.cleans += 1;
    state.used -= 3 * GB;
    return HttpResponse.json({ deleted: 12, freed_bytes: 3 * GB, failed: 0 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => Object.assign(state, { used: 51.5 * GB, cleans: 0 }));
afterAll(() => server.close());

describe("StorageUsage", () => {
  it("shows the data folder against the limit, what fills it, and cleans up on request", async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
        <StorageUsage />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("51.5 GB of 50.0 GB used")).toBeInTheDocument();
    expect(screen.getByText("Footage for hook rewrites")).toBeInTheDocument();
    expect(screen.getByText(/new scans wait/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clean up now" }));
    expect(await screen.findByText("Deleted the files of 12 finished clips and leftovers (3.0 GB).")).toBeInTheDocument();
    expect(await screen.findByText("48.5 GB of 50.0 GB used")).toBeInTheDocument();
    expect(screen.queryByText(/new scans wait/)).not.toBeInTheDocument();
  });
});
