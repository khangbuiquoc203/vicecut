import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { SecretList } from "./SecretList";

const server = setupServer(
  http.get("*/api/v1/secrets", () =>
    HttpResponse.json([
      { name: "telegram_bot_token", is_set: false, source: "none", env_var: "TELEGRAM_BOT_TOKEN", updated_at: null },
      { name: "llm_api_key", is_set: false, source: "none", env_var: "VICECUT_LLM_API_KEY", updated_at: null },
    ]),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterAll(() => server.close());

describe("SecretList", () => {
  it("shows only the secrets a group needs", async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <SecretList names={["telegram_bot_token"]} />
      </QueryClientProvider>,
    );
    expect(await screen.findByLabelText("Telegram bot token")).toBeInTheDocument();
    expect(screen.queryByLabelText("Model API key (optional)")).not.toBeInTheDocument();
  });
});
