import type { Meta, StoryObj } from "@storybook/react-vite";

import type { Storage } from "@/entities/storage";

import { StorageUsageView } from "./StorageUsageView";

const GB = 1024 ** 3;
const parts = (clips: number, footage: number) => [
  { name: "clips", bytes: clips * GB },
  { name: "footage", bytes: footage * GB },
  { name: "recordings", bytes: 0.2 * GB },
  { name: "other", bytes: 0.01 * GB },
];
const roomy: Storage = { used_bytes: 12.2 * GB, limit_bytes: 50 * GB, keep_days: 30, over_limit: false, freeable_bytes: 3.1 * GB, parts: parts(4, 8) };
const full: Storage = { ...roomy, used_bytes: 51.2 * GB, over_limit: true, freeable_bytes: 0, parts: parts(20, 31) };
const base = { busy: false, cleaned: "", error: "", onClean: () => undefined };

const meta: Meta<typeof StorageUsageView> = { title: "Features/Storage usage", component: StorageUsageView };
export default meta;
type Story = StoryObj<typeof StorageUsageView>;

export const Roomy: Story = { args: { ...base, storage: roomy } };
export const Full: Story = { args: { ...base, storage: full } };
export const NoLimit: Story = { args: { ...base, storage: { ...roomy, limit_bytes: 0 } } };
export const Cleaned: Story = { args: { ...base, storage: roomy, cleaned: "Deleted the files of 12 finished clips (3.1 GB)." } };
export const Cleaning: Story = { args: { ...base, storage: roomy, busy: true } };
