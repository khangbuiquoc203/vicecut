import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { TrackedJob } from "@/entities/job";
import type { Recommendation } from "@/entities/setup";
import "@/shared/i18n";

import { ModelDownload } from "./ModelDownload";
import { ModelsStep } from "./ModelsStep";

const GOOD: Recommendation = {
  tier: "gpu_high",
  cpu_cores: 16,
  ram_gb: 32,
  gpu_name: "NVIDIA GeForce RTX 4060 Ti",
  gpu_vram_gb: 16,
  ollama_available: true,
  whisper: { model: "large-v3", device: "cuda", compute_type: "float16" },
  judge_provider: "llm",
  llm_model: "qwen2.5:14b-instruct",
  max_sessions: null,
  installed_models: [],
};

const state: { recommendation: Recommendation; patches: unknown[]; pulls: unknown[] } = { recommendation: GOOD, patches: [], pulls: [] };
const SETTINGS = { version: 3, preset: "balanced", values: {}, ignored_config_paths: [] };

const server = setupServer(
  http.get(/\/api\/v1\/setup\/recommendation$/, () => HttpResponse.json(state.recommendation)),
  http.get(/\/api\/v1\/settings$/, () => HttpResponse.json(SETTINGS, { headers: { ETag: '"3"' } })),
  http.patch(/\/api\/v1\/settings$/, async ({ request }) => {
    state.patches.push({ body: await request.json(), ifMatch: request.headers.get("If-Match") });
    return HttpResponse.json({ settings: { ...SETTINGS, version: 4 }, changes: [], apply_level: "immediate" });
  }),
  http.post(/\/api\/v1\/models\/ollama:pull$/, async ({ request }) => {
    state.pulls.push(await request.json());
    return HttpResponse.json({ job_id: "p1" }, { status: 202 });
  }),
  http.get(/\/api\/v1\/jobs\/p1$/, () =>
    HttpResponse.json({ id: "p1", kind: "pull_model", status: "running", progress: 0.3, step: "pulling model layers", error: null, result_ref: null, params: {}, created_at: "2026-11-22T10:00:00Z", updated_at: "2026-11-22T10:00:00Z" }),
  ),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  state.recommendation = GOOD;
  state.patches = [];
  state.pulls = [];
});
afterAll(() => server.close());

function wrap(children: ReactNode) {
  return <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>{children}</QueryClientProvider>;
}

const IDLE: TrackedJob = { start: () => undefined, running: false, progress: 0, step: "", finished: null, error: "" };

describe("ModelDownload", () => {
  it("offers the download, shows progress, and says when it is ready", () => {
    let starts = 0;
    const { rerender } = render(<ModelDownload title="AI model" name="qwen" hint="why" alreadyThere={false} job={{ ...IDLE, start: () => (starts += 1) }} />);
    fireEvent.click(screen.getByRole("button", { name: "Download" }));
    expect(starts).toBe(1);
    rerender(<ModelDownload title="AI model" name="qwen" hint="why" alreadyThere={false} job={{ ...IDLE, running: true, progress: 0.42, step: "pulling" }} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "42");
    rerender(<ModelDownload title="AI model" name="qwen" hint="why" alreadyThere job={IDLE} />);
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Download" })).not.toBeInTheDocument();
  });

  it("shows why a download failed", () => {
    render(<ModelDownload title="AI model" name="qwen" hint="why" alreadyThere={false} job={{ ...IDLE, error: "disk full" }} />);
    expect(screen.getByText("disk full")).toBeInTheDocument();
  });
});

describe("ModelsStep", () => {
  it("describes the machine and applies the recommended settings against the saved version", async () => {
    render(wrap(<ModelsStep />));
    expect(await screen.findByText(/16 CPU cores, 32 GB memory, NVIDIA GeForce RTX 4060 Ti \(16 GB\)/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Use the recommended settings" }));
    expect(await screen.findByText(/Saved\./)).toBeInTheDocument();
    expect(state.patches).toEqual([
      {
        ifMatch: '"3"',
        body: { ai: { whisper_model: "large-v3", whisper_device: "cuda", whisper_compute_type: "float16", judge_provider: "llm", llm_model: "qwen2.5:14b-instruct" } },
      },
    ]);
  });

  it("downloads the recommended AI model and shows its progress", async () => {
    render(wrap(<ModelsStep />));
    const buttons = await screen.findAllByRole("button", { name: "Download" });
    fireEvent.click(buttons[1] ?? buttons[0] ?? document.body);
    await waitFor(() => expect(state.pulls).toEqual([{ model: "qwen2.5:14b-instruct" }]));
    expect(await screen.findByText(/pulling model layers/)).toBeInTheDocument();
  });

  it("lets you continue without AI", async () => {
    render(wrap(<ModelsStep />));
    fireEvent.click(await screen.findByRole("button", { name: "Continue without AI (chat-based scoring)" }));
    await waitFor(() => expect(state.patches).toHaveLength(1));
    expect(state.patches).toEqual([{ ifMatch: '"3"', body: { ai: { judge_provider: "heuristic" } } }]);
  });

  it("explains what to do when Ollama is missing and hides the AI model download", async () => {
    state.recommendation = { ...GOOD, ollama_available: false, judge_provider: "heuristic", llm_model: null, gpu_name: null, gpu_vram_gb: null };
    render(wrap(<ModelsStep />));
    expect(await screen.findByText(/Ollama was not found/)).toBeInTheDocument();
    expect(screen.getByText(/no NVIDIA GPU/)).toBeInTheDocument();
    expect(screen.queryByText("AI model (Ollama)")).not.toBeInTheDocument();
  });
});
