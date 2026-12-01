import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import "@/shared/i18n";

import { AiTestButton } from "./AiTestButton";
import { CaptionPreview } from "./CaptionPreview";
import { TestMessageButton } from "./TestMessageButton";

const bodies: unknown[] = [];
let aiReply = { latency_ms: 420, reply: "OK", model: "gemma3:12b", installed_models: ["gemma3:12b"], model_installed: true };
const server = setupServer(
  http.post("*/api/v1/settings/ai:test", async ({ request }) => {
    bodies.push(await request.json());
    return HttpResponse.json(aiReply);
  }),
  http.post("*/api/v1/settings/publishing:preview-caption", async ({ request }) => {
    bodies.push(await request.json());
    return HttpResponse.json({ caption: "Không ai ngờ…\n#vn" });
  }),
  http.post("*/api/v1/settings/notifications:test", () =>
    HttpResponse.json({ detail: "set the Telegram chat id and bot token first" }, { status: 422 }),
  ),
);

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  bodies.length = 0;
});
afterAll(() => server.close());

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{children}</QueryClientProvider>);
}

describe("settings tools", () => {
  it("tests the model with the unsaved values and warns when it is not pulled", async () => {
    const draft = { ai: { llm_model: "gemma3:12b" } };
    wrap(<AiTestButton draft={draft} />);
    fireEvent.click(screen.getByRole("button", { name: "Test connection" }));
    expect(await screen.findByText("gemma3:12b answered in 420 ms: “OK”")).toBeInTheDocument();
    expect(bodies).toEqual([{ draft }]);
    aiReply = { ...aiReply, installed_models: ["qwen2.5:7b-instruct"], model_installed: false };
    fireEvent.click(screen.getByRole("button", { name: "Test connection" }));
    expect(await screen.findByText(/ollama pull gemma3:12b/)).toBeInTheDocument();
  });

  it("previews the caption from the server", async () => {
    wrap(<CaptionPreview draft={{ publishing: { base_hashtags: ["#vn"] } }} />);
    await waitFor(() => expect(screen.getByText(/Không ai ngờ/)).toBeInTheDocument(), { timeout: 2000 });
    expect(bodies).toEqual([{ draft: { publishing: { base_hashtags: ["#vn"] } } }]);
  });

  it("shows why a test message could not be sent", async () => {
    wrap(<TestMessageButton draft={{}} />);
    fireEvent.click(screen.getByRole("button", { name: "Send test message" }));
    expect(await screen.findByText("set the Telegram chat id and bot token first")).toBeInTheDocument();
  });
});
