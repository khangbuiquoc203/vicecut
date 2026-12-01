import type { Meta, StoryObj } from "@storybook/react-vite";

import { PublicationButtons } from "./PublicationButtons";

const base = { busy: false, error: "", onAction: () => undefined };

const meta: Meta<typeof PublicationButtons> = { title: "Features/Publication actions", component: PublicationButtons };
export default meta;
type Story = StoryObj<typeof PublicationButtons>;

export const Failed: Story = { args: { ...base, status: "failed" } };
export const Held: Story = { args: { ...base, status: "held" } };
export const Retrying: Story = { args: { ...base, status: "failed", busy: true } };
export const RetryFailed: Story = { args: { ...base, status: "failed", error: "publication p1 is not failed" } };
export const Published: Story = { args: { ...base, status: "published" } };
