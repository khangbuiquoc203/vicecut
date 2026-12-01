import type { Meta, StoryObj } from "@storybook/react-vite";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";

import type { Clip } from "./api";
import { ClipCard } from "./ClipCard";

// A tiny 9:16 placeholder still (an SVG), so the story needs no server.
const STILL = `data:image/svg+xml,${encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" width="90" height="160"><rect width="90" height="160" fill="#3b6e8f"/><rect y="100" width="90" height="60" fill="#c8a165"/></svg>',
)}`;
const base: Clip = {
  id: "demo-clip-1", hook: "Đang chạy trốn thì gặp cả đội cảnh sát chốt đường =)))", channel_name: "Anh Ba Gaming",
  status: "pending_review", viral_score: 7, duration_s: 31, layout: "blur", created_at: "2026-11-30T14:58:00Z",
  media_url: "/demo.mp4", thumbnail_url: STILL,
};

function InRouter({ clip }: { clip: Clip }) {
  const rootRoute = createRootRoute();
  const route = createRoute({ getParentRoute: () => rootRoute, path: "/", component: () => <ClipCard clip={clip} /> });
  const router = createRouter({ routeTree: rootRoute.addChildren([route]), history: createMemoryHistory({ initialEntries: ["/"] }) });
  return <RouterProvider router={router} />;
}

const meta = {
  title: "Entities/ClipCard",
  component: InRouter,
  args: { clip: base },
  decorators: [(Story) => <div className="w-56">{Story()}</div>],
} satisfies Meta<typeof InRouter>;
export default meta;
type Story = StoryObj<typeof meta>;

export const AwaitingReview: Story = {};
export const Published: Story = { args: { clip: { ...base, status: "published", viral_score: 9 } } };
export const NoVideo: Story = { args: { clip: { ...base, media_url: null, thumbnail_url: null, status: "failed" } } };
