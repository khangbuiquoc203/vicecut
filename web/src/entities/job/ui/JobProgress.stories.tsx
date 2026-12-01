import type { Decorator, Meta, StoryObj } from "@storybook/react-vite";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";

import type { Job } from "../api";
import type { JobDetail, JobItem, Stage } from "../progress";
import { ItemList } from "./ItemList";
import { JobLine } from "./JobLine";
import { JobProgressSummary } from "./JobProgressSummary";
import { StageStepper } from "./StageStepper";

const stage = (key: string, over: Partial<Stage> = {}): Stage => ({
  key,
  status: "pending",
  weight: 1,
  fraction: 0,
  detail: "",
  items_done: 0,
  items_total: null,
  metrics: {},
  error: null,
  ...over,
});
const done = (key: string): Stage => stage(key, { status: "done", fraction: 1 });

const downloading = stage("downloading", {
  status: "running",
  fraction: 0.38,
  detail: "Downloading the section 02:14:30-02:16:10 (clip 2/5)",
  items_done: 1,
  items_total: 5,
  metrics: { bytes_done: 312_400_000, bytes_total: 820_000_000, bytes_per_s: 6_100_000 },
});

const NOW = Date.now();
const detail = (over: Partial<JobDetail> = {}): JobDetail => ({
  stages: [done("metadata"), done("chat_replay"), done("detecting"), downloading, stage("transcribing"), stage("rating"), stage("rendering")],
  current_stage: "downloading",
  overall: 0.42,
  eta_s: 83,
  started_at: new Date(NOW - 125_000).toISOString(),
  updated_at: new Date(NOW).toISOString(),
  items: [],
  ...over,
});

const job = (over: Partial<Job> = {}): Job => ({
  id: "j1",
  kind: "scan_vod",
  status: "running",
  progress: 0.42,
  step: "Downloading",
  error: null,
  result_ref: null,
  params: {},
  created_at: new Date(NOW).toISOString(),
  updated_at: new Date(NOW).toISOString(),
  detail: detail(),
  ...over,
});

const ITEMS: JobItem[] = [
  { key: "m1", label: "12:41 · chat score 8.0", status: "done", clip_id: "m1", reason: null },
  { key: "m2", label: "47:09 · chat score 7.0", status: "rejected", clip_id: null, reason: "score 4: lacks context" },
  { key: "m3", label: "1:02:17 · chat score 9.0", status: "running", clip_id: null, reason: null },
  { key: "m4", label: "1:30:55 · chat score 7.0", status: "pending", clip_id: null, reason: null },
  { key: "m5", label: "1:44:02 · chat score 6.5", status: "failed", clip_id: null, reason: "VOD download failed" },
  { key: "m6", label: "1:51:10 · chat score 6.0", status: "skipped", clip_id: null, reason: "Enough clips already" },
];

const withRouter: Decorator = (Story) => {
  const root = createRootRoute();
  const home = createRoute({ getParentRoute: () => root, path: "/", component: Story });
  const clip = createRoute({ getParentRoute: () => root, path: "/clips/$clipId", component: () => null });
  const router = createRouter({
    routeTree: root.addChildren([home, clip]),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  return <RouterProvider router={router} />;
};

const meta: Meta = { title: "Entities/Job progress" };
export default meta;
type Story = StoryObj;

const frame = (children: React.ReactNode) => <div className="max-w-md">{children}</div>;

export const Running: Story = { render: () => frame(<StageStepper detail={detail()} />) };
export const Failed: Story = {
  render: () =>
    frame(
      <StageStepper
        detail={detail({
          stages: [done("metadata"), stage("chat_replay", { status: "failed", error: "no chat replay available for abc123" }), stage("detecting")],
          current_stage: "chat_replay",
          eta_s: null,
        })}
      />,
    ),
};
export const FinishedWithSkippedStages: Story = {
  render: () =>
    frame(
      <StageStepper
        detail={detail({
          stages: [done("metadata"), done("chat_replay"), done("detecting"), stage("downloading", { status: "skipped" }), stage("rendering", { status: "skipped" })],
          current_stage: null,
          eta_s: 0,
        })}
      />,
    ),
};
export const ChatAndRendering: Story = {
  render: () =>
    frame(
      <StageStepper
        detail={detail({
          stages: [
            done("metadata"),
            stage("detecting", { status: "running", fraction: 0.4, detail: "Reading chat: 41,200 messages, up to 49:10", metrics: { messages: 41200, seconds_done: 2950, seconds_total: 7390 } }),
            stage("rendering", { status: "pending" }),
          ],
          current_stage: "detecting",
        })}
      />,
    ),
};
export const Rendering: Story = {
  render: () =>
    frame(
      <StageStepper
        detail={detail({
          stages: [
            done("hook"),
            stage("rendering", { status: "running", fraction: 0.55, detail: "Rendering the vertical clip", metrics: { seconds_done: 24.8, seconds_total: 45, speed_x: 2.4 } }),
          ],
          current_stage: "rendering",
        })}
      />,
    ),
};

export const MomentList: Story = { decorators: [withRouter], render: () => frame(<ItemList items={ITEMS} />) };

export const SummaryWithEta: Story = { render: () => frame(<JobProgressSummary job={job()} />) };
export const SummaryEstimating: Story = { render: () => frame(<JobProgressSummary job={job({ detail: detail({ eta_s: null }), progress: 0.03 })} />) };
export const SummaryFinished: Story = {
  render: () => frame(<JobProgressSummary job={job({ status: "succeeded", progress: 1, detail: detail({ eta_s: 0 }) })} />),
};

export const OneLine: Story = {
  render: () =>
    frame(
      <div className="flex flex-col gap-4">
        <JobLine job={job()} />
        <JobLine job={job({ kind: "rehook_clip", progress: 0, detail: null, step: "", status: "queued" })} />
      </div>,
    ),
};
