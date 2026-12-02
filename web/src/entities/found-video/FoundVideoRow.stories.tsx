import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "@/shared/ui";

import type { FoundVideo } from "./api";
import { FoundVideoRow } from "./FoundVideoRow";

const NOW = Date.parse("2026-11-26T12:00:00Z");
const base: FoundVideo = {
  video_id: "demoGta6a01",
  url: "https://www.youtube.com/watch?v=demoGta6a01",
  title: "GTA 6 tập 1: lần đầu đặt chân tới Vice City",
  channel_name: "Vice City Việt Nam",
  channel_handle: "@vicecityvn",
  duration_s: 10_920,
  views: 412_000,
  published_at: "2026-11-25T16:00:00Z",
  was_live: true,
  views_per_hour: 20_600,
  from_followed: false,
  status: "new",
};
const actions = (
  <div className="flex gap-2">
    <Button size="sm" variant="primary">
      Scan
    </Button>
    <Button size="sm" variant="ghost">
      Dismiss
    </Button>
  </div>
);

const meta = {
  title: "Entities/FoundVideoRow",
  component: FoundVideoRow,
  args: { video: base, now: NOW, actions },
  decorators: [
    (Story) => (
      <ul className="max-w-3xl divide-y divide-border rounded-lg border border-border bg-surface">
        <li>{Story()}</li>
      </ul>
    ),
  ],
} satisfies Meta<typeof FoundVideoRow>;
export default meta;
type Story = StoryObj<typeof meta>;

export const LiveReplay: Story = {};
export const Upload: Story = {
  args: { video: { ...base, was_live: false, duration_s: 1_680, published_at: "2026-11-22T08:00:00Z", views: 64_200 } },
};
export const FromAFollowedChannel: Story = { args: { video: { ...base, from_followed: true } } };
export const LongTitleNoActions: Story = {
  args: {
    video: { ...base, title: `${base.title} — phần mở rộng với rất nhiều chữ để xem tiêu đề dài bị cắt thế nào` },
    actions: undefined,
  },
};
