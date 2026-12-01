import type { Meta, StoryObj } from "@storybook/react-vite";

import type { HealthReport } from "@/entities/health";

import { HealthPanel } from "./HealthPanel";

const BLOCKED: HealthReport = {
  checked_at: "2026-11-22T10:00:00Z",
  overall: "blocker",
  can_start: false,
  results: [
    { id: "ffmpeg", title: "ffmpeg (6+, with libass and libx264)", severity: "blocker", passed: false, state: "blocker", detail: "ffmpeg was not found", fix_hint: "Run: winget install Gyan.FFmpeg  (then open a new terminal)." },
    { id: "youtube", title: "yt-dlp can reach YouTube", severity: "blocker", passed: false, state: "blocker", detail: "YouTube is asking for a sign-in (bot check)", fix_hint: "In Settings > Live you can give yt-dlp cookies from your own account." },
    { id: "llm_model", title: "The AI model is pulled", severity: "warning", passed: false, state: "warning", detail: "qwen2.5:7b-instruct is not pulled", fix_hint: "Run: ollama pull qwen2.5:7b-instruct" },
    { id: "gpu", title: "NVIDIA GPU (CUDA)", severity: "info", passed: false, state: "info", detail: "none detected: transcription runs on the CPU (slower)", fix_hint: "" },
    { id: "font", title: "Vietnamese subtitle font", severity: "warning", passed: true, state: "ok", detail: "font files found", fix_hint: "" },
  ],
};
const HEALTHY: HealthReport = { ...BLOCKED, overall: "ok", can_start: true, results: BLOCKED.results.filter((r) => r.passed) };
const NONE: HealthReport = { checked_at: null, overall: null, can_start: true, results: [] };
const noop = () => undefined;
const idle = { running: false, progress: 0, step: "", error: "", onRun: noop };

const meta: Meta<typeof HealthPanel> = { title: "Features/Health panel", component: HealthPanel };
export default meta;
type Story = StoryObj<typeof HealthPanel>;

export const WithBlockers: Story = { args: { report: BLOCKED, ...idle } };
export const AllHealthy: Story = { args: { report: HEALTHY, ...idle } };
export const Running: Story = { args: { report: NONE, ...idle, running: true, progress: 0.45, step: "Checking ollama" } };
export const Loading: Story = { args: { report: undefined, ...idle } };
export const Failed: Story = { args: { report: NONE, ...idle, error: "Could not start the checks. The server did not answer." } };
