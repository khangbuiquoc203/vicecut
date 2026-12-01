import type { Meta, StoryObj } from "@storybook/react-vite";

import type { TrackedJob } from "@/entities/job";

import { ModelDownload } from "./ModelDownload";

const idle: TrackedJob = { start: () => undefined, running: false, progress: 0, step: "", finished: null, error: "" };
const base = {
  title: "AI model (Ollama)",
  name: "qwen2.5:14b-instruct",
  hint: "Rates each moment and writes the hook title and caption in Vietnamese.",
  alreadyThere: false,
};

const meta: Meta<typeof ModelDownload> = { title: "Features/Model download", component: ModelDownload };
export default meta;
type Story = StoryObj<typeof ModelDownload>;

export const NotDownloaded: Story = { args: { ...base, job: idle } };
export const Downloading: Story = { args: { ...base, job: { ...idle, running: true, progress: 0.42, step: "pulling model layers" } } };
export const Ready: Story = { args: { ...base, alreadyThere: true, job: idle } };
export const Failed: Story = { args: { ...base, job: { ...idle, error: "Ollama could not pull qwen2.5:14b-instruct: file does not exist" } } };
