import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { ChangePasswordCard } from "./ChangePasswordCard";

const state: { enabled: boolean; bodies: unknown[] } = { enabled: false, bodies: [] };
const server = setupServer(
  http.get(/\/api\/v1\/auth\/session$/, () => HttpResponse.json({ enabled: state.enabled, authenticated: true })),
  http.put(/\/api\/v1\/auth\/password$/, async ({ request }) => {
    state.bodies.push(await request.json());
    return new HttpResponse(null, { status: 204 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.enabled = false;
  state.bodies = [];
});
afterAll(() => server.close());

function show() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
      <ChangePasswordCard />
    </QueryClientProvider>,
  );
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

describe("ChangePasswordCard", () => {
  it("sets a first password without asking for a current one", async () => {
    show();
    expect(await screen.findByText(/Set a password to protect it/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Current password")).not.toBeInTheDocument();
    fill("New password (8+ characters)", "a long enough one");
    fill("Repeat the new password", "a long enough one");
    fireEvent.click(screen.getByRole("button", { name: "Set password" }));
    await waitFor(() => expect(state.bodies).toEqual([{ current_password: "", new_password: "a long enough one" }]));
  });

  it("asks for the current password once one exists", async () => {
    state.enabled = true;
    show();
    await screen.findByLabelText("Current password");
    fill("Current password", "old one here");
    fill("New password (8+ characters)", "brand new one");
    fill("Repeat the new password", "brand new one");
    fireEvent.click(screen.getByRole("button", { name: "Change password" }));
    await waitFor(() => expect(state.bodies).toEqual([{ current_password: "old one here", new_password: "brand new one" }]));
  });

  it("does not submit when the two new passwords differ", async () => {
    show();
    fill("New password (8+ characters)", "a long enough one");
    fill("Repeat the new password", "something else");
    expect(await screen.findByText("The two passwords do not match.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Set password" })).toBeDisabled();
    expect(state.bodies).toEqual([]);
  });
});
