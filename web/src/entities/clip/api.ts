import { useInfiniteQuery, useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Clip = Schemas["ClipOut"];
export type ClipDetail = Schemas["ClipDetailOut"];

export const clipKeys = {
  all: ["clips"] as const,
  list: (statuses: readonly string[]) => ["clips", "list", statuses] as const,
  detail: (id: string) => ["clips", "detail", id] as const,
  preview: (id: string) => ["clips", "preview", id] as const,
};

const PAGE_SIZE = 24;

export function useClips(statuses: readonly string[]) {
  return useInfiniteQuery({
    queryKey: clipKeys.list(statuses),
    initialPageParam: "",
    queryFn: ({ pageParam }) =>
      call(
        api.GET("/api/v1/clips", {
          params: { query: { status: [...statuses], limit: PAGE_SIZE, cursor: pageParam } },
        }),
      ),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });
}

export function useClip(id: string) {
  return useQuery({
    queryKey: clipKeys.detail(id),
    queryFn: () => call(api.GET("/api/v1/clips/{clip_id}", { params: { path: { clip_id: id } } })),
  });
}

/** The caption a post of this clip would carry now (template and base hashtags added). */
export function useClipPostPreview(id: string) {
  return useQuery({
    queryKey: clipKeys.preview(id),
    queryFn: () => call(api.GET("/api/v1/clips/{clip_id}/post-preview", { params: { path: { clip_id: id } } })),
  });
}
