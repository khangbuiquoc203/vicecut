import { describe, expect, it } from "vitest";

import type { FoundVideo } from "./api";
import { arrangeVideos } from "./arrange";

function video(id: string, over: Partial<FoundVideo>): FoundVideo {
  return {
    video_id: id, url: "", title: id, channel_name: "", channel_handle: "", duration_s: 3600, views: 0,
    published_at: "2026-11-26T10:00:00Z", was_live: false, views_per_hour: 0, from_followed: false, status: "new", ...over,
  };
}

const VIDEOS = [
  video("old-long-live", { published_at: "2026-11-20T00:00:00Z", duration_s: 9000, was_live: true, views_per_hour: 10 }),
  video("new-hot", { published_at: "2026-11-26T00:00:00Z", views_per_hour: 900, from_followed: true }),
  video("mid", { published_at: "2026-11-23T00:00:00Z", duration_s: 5000, views_per_hour: 100 }),
];

describe("arrangeVideos", () => {
  it("sorts by views per hour, date or length", () => {
    expect(arrangeVideos(VIDEOS, "trending", "all").map((v) => v.video_id)).toEqual(["new-hot", "mid", "old-long-live"]);
    expect(arrangeVideos(VIDEOS, "newest", "all").map((v) => v.video_id)).toEqual(["new-hot", "mid", "old-long-live"]);
    expect(arrangeVideos(VIDEOS, "longest", "all").map((v) => v.video_id)).toEqual(["old-long-live", "mid", "new-hot"]);
  });

  it("keeps one kind: followed channels, live replays or uploads", () => {
    expect(arrangeVideos(VIDEOS, "trending", "followed").map((v) => v.video_id)).toEqual(["new-hot"]);
    expect(arrangeVideos(VIDEOS, "trending", "live").map((v) => v.video_id)).toEqual(["old-long-live"]);
    expect(arrangeVideos(VIDEOS, "trending", "upload")).toHaveLength(2);
  });
});
