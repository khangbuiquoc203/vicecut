import type { Meta, StoryObj } from "@storybook/react-vite";

import { DataTable } from "./DataTable";
import { DetailList } from "./DetailList";

function Data() {
  return (
    <div className="flex max-w-3xl flex-col gap-8">
      <DetailList
        items={[
          { label: "Reason", value: "The streamer screams when the car lands on the roof; chat explodes for 20 seconds." },
          { label: "Chat score", value: "0.85" },
          { label: "Source", value: "Watch the source on YouTube (from 12:41)" },
        ]}
      />
      <DataTable
        label="Clips"
        columns={[
          { key: "hook", header: "Hook" },
          { key: "channel", header: "Channel" },
          { key: "score", header: "AI score", align: "end" },
        ]}
        rows={[
          { key: "1", cells: { hook: "Khi donate 50 đồng mà streamer cảm động", channel: "Mèo Lười Gaming", score: "7/10" } },
          { key: "2", cells: { hook: "\"Người yêu tôi là cái bàn phím\"", channel: "Anh Ba Gaming", score: "6/10" } },
        ]}
      />
    </div>
  );
}

const meta = { title: "Foundations/Data", component: Data } satisfies Meta<typeof Data>;

export default meta;

export const DetailsAndTable: StoryObj<typeof meta> = {};
