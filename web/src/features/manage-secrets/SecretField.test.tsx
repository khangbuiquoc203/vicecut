import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { SecretStatus } from "@/entities/settings";
import "@/shared/i18n";

import { SecretField } from "./SecretField";

const calls: { method: string; body: unknown }[] = [];
const server = setupServer(
  http.put("*/api/v1/secrets/telegram_bot_token", async ({ request }) => {
    calls.push({ method: "PUT", body: await request.json() });
    return HttpResponse.json({ name: "telegram_bot_token", is_set: true, source: "vault", env_var: "TELEGRAM_BOT_TOKEN", updated_at: null });
  }),
  http.delete("*/api/v1/secrets/telegram_bot_token", () => {
    calls.push({ method: "DELETE", body: null });
    return new HttpResponse(null, { status: 204 });
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  calls.length = 0;
});
afterAll(() => server.close());

const NOT_SET: SecretStatus = { name: "telegram_bot_token", is_set: false, source: "none", env_var: "TELEGRAM_BOT_TOKEN", updated_at: null };

function renderField(secret: SecretStatus) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <SecretField secret={secret} />
    </QueryClientProvider>,
  );
}

describe("SecretField", () => {
  it("sends the value once and clears the input (it is never shown again)", async () => {
    renderField(NOT_SET);
    const input = screen.getByLabelText("Telegram bot token");
    expect(input).toHaveAttribute("type", "password");
    fireEvent.change(input, { target: { value: "123:abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(input).toHaveValue(""));
    expect(calls).toEqual([{ method: "PUT", body: { value: "123:abc" } }]);
  });

  it("removes a vault secret and locks one set by the environment", async () => {
    renderField({ ...NOT_SET, is_set: true, source: "vault" });
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(calls).toEqual([{ method: "DELETE", body: null }]));
  });

  it("is read-only when the environment variable is set", () => {
    renderField({ ...NOT_SET, is_set: true, source: "environment" });
    expect(screen.getByLabelText("Telegram bot token")).toBeDisabled();
    expect(screen.getByText("Set via environment variable TELEGRAM_BOT_TOKEN. Change it there.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove" })).not.toBeInTheDocument();
  });
});
