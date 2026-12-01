import type { Meta, StoryObj } from "@storybook/react-vite";

import { AccountStatusBadge } from "@/entities/account";
import { ChannelStatusBadge } from "@/entities/channel";
import { ClipStatusBadge } from "@/entities/clip";

const CLIP = ["detected", "rejected_auto", "pending_review", "approved", "rejected", "scheduled", "publishing", "published", "failed"];
const CHANNEL = ["following", "paused", "suggested", "ignored", "blocked"];
const ACCOUNT = ["connected", "needs_login"];

function Gallery() {
  return (
    <div className="flex flex-col gap-6">
      <section aria-label="Clip status" className="flex flex-wrap gap-2">
        {CLIP.map((status) => (
          <ClipStatusBadge key={status} status={status} />
        ))}
      </section>
      <section aria-label="Streamer status" className="flex flex-wrap gap-2">
        {CHANNEL.map((status) => (
          <ChannelStatusBadge key={status} status={status} />
        ))}
      </section>
      <section aria-label="Account status" className="flex flex-wrap gap-2">
        {ACCOUNT.map((status) => (
          <AccountStatusBadge key={status} status={status} />
        ))}
      </section>
    </div>
  );
}

const meta: Meta<typeof Gallery> = { title: "Entities/Status badges", component: Gallery };
export default meta;

export const AllStatuses: StoryObj<typeof Gallery> = {};
