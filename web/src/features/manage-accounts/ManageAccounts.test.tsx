import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { Account } from "@/entities/account";
import "@/shared/i18n";

import { AccountActions } from "./AccountActions";
import { AddAccountDialog } from "./AddAccountDialog";

const requests: { method: string; path: string; body: unknown }[] = [];
const account: Account = { id: "a1", name: "main", method: "browser", status: "needs_login", created_at: "2026-11-22T10:00:00Z" };

const server = setupServer(
  http.post(/\/api\/v1\/accounts$/, async ({ request }) => {
    const body: unknown = await request.json();
    requests.push({ method: "POST", path: "/accounts", body });
    if (typeof body === "object" && body !== null && Reflect.get(body, "name") === "main") {
      return HttpResponse.json({ detail: "account 'main' already exists", code: "invalid_request" }, { status: 422 });
    }
    return HttpResponse.json({ ...account, id: "a2" }, { status: 201 });
  }),
  http.post(/\/api\/v1\/accounts\/a1:verify$/, () => {
    requests.push({ method: "POST", path: "/accounts/a1:verify", body: null });
    return HttpResponse.json({ ...account, status: "connected" });
  }),
  http.delete(/\/api\/v1\/accounts\/a1$/, () => {
    requests.push({ method: "DELETE", path: "/accounts/a1", body: null });
    return new HttpResponse(null, { status: 204 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => requests.splice(0));
afterAll(() => server.close());

function renderWithClient(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(<QueryClientProvider client={client}>{children}</QueryClientProvider>);
}

describe("AddAccountDialog", () => {
  it("adds an account with the chosen method and closes", async () => {
    renderWithClient(<AddAccountDialog />);
    fireEvent.click(screen.getByRole("button", { name: "Add account" }));
    fireEvent.change(screen.getByLabelText("Account name"), { target: { value: " second " } });
    fireEvent.click(screen.getByRole("radio", { name: "Official API (experimental)" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add account" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(requests).toEqual([{ method: "POST", path: "/accounts", body: { name: "second", method: "official" } }]);
  });

  it("shows the server's reason when the name is taken", async () => {
    renderWithClient(<AddAccountDialog />);
    fireEvent.click(screen.getByRole("button", { name: "Add account" }));
    fireEvent.change(screen.getByLabelText("Account name"), { target: { value: "main" } });
    fireEvent.submit(screen.getByLabelText("Account name"));
    expect(await screen.findByText("account 'main' already exists")).toBeInTheDocument();
  });
});

describe("AccountActions", () => {
  it("verifies the sign-in", async () => {
    renderWithClient(<AccountActions account={account} />);
    fireEvent.click(screen.getByRole("button", { name: "Verify" }));
    await waitFor(() => expect(requests).toEqual([{ method: "POST", path: "/accounts/a1:verify", body: null }]));
  });

  it("removes only after confirmation", async () => {
    renderWithClient(<AccountActions account={account} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(requests).toEqual([]);
    expect(screen.getByRole("dialog")).toHaveTextContent("Remove main?");
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(requests).toEqual([{ method: "DELETE", path: "/accounts/a1", body: null }]));
  });
});
