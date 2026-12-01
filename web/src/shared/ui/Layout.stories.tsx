import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { Button } from "./Button";
import { Card } from "./Card";
import { Dialog } from "./Dialog";
import { PageHeader } from "./PageHeader";
import { StatCard } from "./StatCard";
import { Tabs } from "./Tabs";

function Gallery() {
  const [tab, setTab] = useState("pending");
  const [open, setOpen] = useState(false);
  return (
    <div className="flex max-w-3xl flex-col gap-8">
      <PageHeader title="Page title" subtitle="One sentence about what this page is for." actions={<Button variant="primary">Primary action</Button>} />
      <Tabs
        label="Clip status"
        value={tab}
        onValueChange={setTab}
        items={[
          { value: "pending", label: "Awaiting review" },
          { value: "scheduled", label: "Approved" },
          { value: "published", label: "Published" },
        ]}
      />
      <section aria-label="Stats" className="grid gap-3 sm:grid-cols-4">
        <StatCard label="Moments (24h)" value="14" />
        <StatCard label="Awaiting review" value="3" tone="warning" />
        <StatCard label="Failed posts" value="1" tone="danger" />
        <StatCard label="Published" value="9" tone="success" />
      </section>
      <Card>
        <p className="text-body">A card holds one idea. Use it for a form, a list item or a summary.</p>
      </Card>
      <div>
        <Button onClick={() => setOpen(true)}>Open dialog</Button>
        <Dialog open={open} onOpenChange={setOpen} title="Remove Mèo Lười Gaming?" description="The engine stops watching this channel. Clips already made are kept.">
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => setOpen(false)}>
              Remove
            </Button>
          </div>
        </Dialog>
      </div>
    </div>
  );
}

const meta: Meta<typeof Gallery> = { title: "Foundations/Layout", component: Gallery };
export default meta;

export const Closed: StoryObj<typeof Gallery> = {};

export const DialogOpen: StoryObj<typeof Gallery> = {
  play: async ({ canvas, userEvent }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Open dialog" }));
  },
};
