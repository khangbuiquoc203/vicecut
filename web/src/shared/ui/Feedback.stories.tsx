import type { Meta, StoryObj } from "@storybook/react-vite";

import { Badge, type Tone } from "./Badge";
import { Button } from "./Button";
import { EmptyState } from "./EmptyState";
import { InlineAlert } from "./InlineAlert";
import { ProgressBar } from "./ProgressBar";
import { Skeleton } from "./Skeleton";

const TONES: readonly Tone[] = ["neutral", "accent", "success", "warning", "danger", "info"];

function Gallery() {
  return (
    <div className="flex max-w-2xl flex-col gap-8">
      <section aria-label="Badges" className="flex flex-wrap gap-2">
        {TONES.map((tone) => (
          <Badge key={tone} tone={tone}>
            {tone}
          </Badge>
        ))}
      </section>
      <section aria-label="Alerts" className="flex flex-col gap-3">
        <InlineAlert tone="danger" action={<Button size="sm">Retry</Button>}>
          Could not load data. The server did not answer.
        </InlineAlert>
        <InlineAlert tone="warning">The engine is stopped, so nothing is being recorded.</InlineAlert>
        <InlineAlert tone="info">Changes apply on the next check, no restart needed.</InlineAlert>
        <InlineAlert tone="success">Caption updated.</InlineAlert>
      </section>
      <section aria-label="Progress" className="flex flex-col gap-3">
        <ProgressBar value={0} label="Not started" />
        <ProgressBar value={0.45} label="Rendering" />
        <ProgressBar value={1} label="Done" />
      </section>
      <section aria-label="Loading" className="flex flex-col gap-2">
        <Skeleton className="h-6 w-48" />
        <Skeleton className="h-24" />
      </section>
      <EmptyState message="No clips here yet. Scan a past live stream to get your first clip." action={<Button variant="primary">Scan a video</Button>} />
    </div>
  );
}

const meta: Meta<typeof Gallery> = { title: "Foundations/Feedback", component: Gallery };
export default meta;

export const AllStates: StoryObj<typeof Gallery> = {};
