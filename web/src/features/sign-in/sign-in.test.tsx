import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { LoginForm } from "./LoginForm";
import { SignOutButton } from "./SignOutButton";

const state: { enabled: boolean; passwords: string[]; logouts: number } = { enabled: true, passwords: [], logouts: 0 };
const server = setupServer(
  http.get(/\/api\/v1\/auth\/session$/, () => HttpResponse.json({ enabled: state.enabled, authenticated: true })),
  http.post(/\/api\/v1\/auth\/login$/, async ({ request }) => {
    const body: unknown = await request.json();
    const password = typeof body === "object" && body !== null ? Reflect.get(body, "password") : "";
    state.passwords.push(String(password));
    if (password === "wrong") {
      return HttpResponse.json({ detail: "wrong password", code: "unauthenticated" }, { status: 401 });
    }
    if (password === "slow-down") {
      return HttpResponse.json({ detail: "too many failed attempts; try again in 30 s", code: "rate_limited" }, { status: 429 });
    }
    return new HttpResponse(null, { status: 204 });
  }),
  http.post(/\/api\/v1\/auth\/logout$/, () => {
    state.logouts += 1;
    return new HttpResponse(null, { status: 204 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.enabled = true;
  state.passwords = [];
  state.logouts = 0;
});
afterAll(() => server.close());

function show(children: ReactNode) {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>{children}</QueryClientProvider>);
}

function submit(password: string) {
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("LoginForm", () => {
  it("sends the password and keeps it out of the page", async () => {
    show(<LoginForm />);
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
    submit("hunter2hunter2");
    await waitFor(() => expect(state.passwords).toEqual(["hunter2hunter2"]));
  });

  it("shows the server's reason for a wrong password", async () => {
    show(<LoginForm />);
    submit("wrong");
    expect(await screen.findByText("wrong password")).toBeInTheDocument();
  });

  it("shows how long to wait when rate limited", async () => {
    show(<LoginForm />);
    submit("slow-down");
    expect(await screen.findByText(/try again in 30 s/)).toBeInTheDocument();
  });
});

describe("SignOutButton", () => {
  it("signs out when the password is on", async () => {
    show(<SignOutButton />);
    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(state.logouts).toBe(1));
  });

  it("is not shown when Studio has no password", async () => {
    state.enabled = false;
    show(<SignOutButton />);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument());
  });
});
