import type { FoundVideo } from "./api";

export const VIDEO_SORTS = ["trending", "newest", "longest"] as const;
export type VideoSort = (typeof VIDEO_SORTS)[number];
export const VIDEO_KINDS = ["all", "followed", "live", "upload"] as const;
export type VideoKind = (typeof VIDEO_KINDS)[number];

const ORDER: Record<VideoSort, (a: FoundVideo, b: FoundVideo) => number> = {
  trending: (a, b) => b.views_per_hour - a.views_per_hour,
  newest: (a, b) => Date.parse(b.published_at) - Date.parse(a.published_at),
  longest: (a, b) => b.duration_s - a.duration_s,
};

const KEEP: Record<VideoKind, (video: FoundVideo) => boolean> = {
  all: () => true,
  followed: (video) => video.from_followed,
  live: (video) => video.was_live,
  upload: (video) => !video.was_live,
};

/** The found videos of one kind, in the chosen order (a new array; the input is not touched). */
export function arrangeVideos(videos: readonly FoundVideo[], sort: VideoSort, kind: VideoKind): FoundVideo[] {
  return videos.filter(KEEP[kind]).sort(ORDER[sort]);
}

export function isVideoSort(value: string): value is VideoSort {
  return VIDEO_SORTS.some((sort) => sort === value);
}

export function isVideoKind(value: string): value is VideoKind {
  return VIDEO_KINDS.some((kind) => kind === value);
}
