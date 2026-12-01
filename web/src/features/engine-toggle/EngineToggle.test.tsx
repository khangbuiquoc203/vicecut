import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { EngineToggle } from "./EngineToggle";

const server = setupServer(
  http.get(/\/api\/v1\/engine$/, () => HttpResponse.json({ state: "stopped", detail: "" })),
  http.post(/\/api\/v1\/engine:start$/, () => HttpResponse.json({ state: "running", detail: "" })),
  http.post(/\/api\/v1\/engine:stop$/, () => HttpResponse.json({ state: "stopped", detail: "" })),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterAll(() => server.close());

describe("EngineToggle", () => {
  it("starts and stops the engine", async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <EngineToggle />
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/Stopped/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Start engine" }));
    expect(await screen.findByText(/Running/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Stop engine" }));
    expect(await screen.findByText(/Stopped/)).toBeInTheDocument();
  });
});
