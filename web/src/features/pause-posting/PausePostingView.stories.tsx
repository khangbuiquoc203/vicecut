import type { Meta, StoryObj } from "@storybook/react-vite";

import { PausePostingView } from "./PausePostingView";

const base = { busy: false, error: "", onToggle: () => undefined };

const meta: Meta<typeof PausePostingView> = { title: "Features/Pause posting", component: PausePostingView };
export default meta;
type Story = StoryObj<typeof PausePostingView>;

export const Posting: Story = { args: { ...base, paused: false } };
export const Paused: Story = { args: { ...base, paused: true } };
export const Saving: Story = { args: { ...base, paused: false, busy: true } };
export const Failed: Story = { args: { ...base, paused: true, error: "settings changed in another tab: reload and try again" } };
