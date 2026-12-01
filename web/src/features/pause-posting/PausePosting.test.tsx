import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { PausePosting } from "./PausePosting";

const state: { paused: boolean; version: number; patches: { body: unknown; ifMatch: string | null }[] } = {
  paused: false,
  version: 7,
  patches: [],
};
const settings = () => ({ version: state.version, preset: "balanced", values: { publishing: { paused: state.paused } }, ignored_config_paths: [] });
const server = setupServer(
  http.get(/\/api\/v1\/settings$/, () => HttpResponse.json(settings())),
  http.patch(/\/api\/v1\/settings$/, async ({ request }) => {
    state.patches.push({ body: await request.json(), ifMatch: request.headers.get("If-Match") });
    state.paused = !state.paused;
    state.version += 1;
    return HttpResponse.json({ settings: settings(), apply_level: "immediate", restart_paths: [] });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => Object.assign(state, { paused: false, version: 7, patches: [] }));
afterAll(() => server.close());

describe("PausePosting", () => {
  it("pauses posting, says so, and resumes", async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
        <PausePosting />
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Pause posting" }));
    expect(await screen.findByText(/Posting is paused/)).toBeInTheDocument();
    expect(state.patches[0]).toEqual({ body: { publishing: { paused: true } }, ifMatch: '"7"' });
    fireEvent.click(screen.getByRole("button", { name: "Resume posting" }));
    await waitFor(() => expect(screen.queryByText(/Posting is paused/)).not.toBeInTheDocument());
    expect(state.patches[1]?.body).toEqual({ publishing: { paused: false } });
  });
});
