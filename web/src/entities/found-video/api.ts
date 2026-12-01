import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type FoundVideo = Schemas["FoundVideoOut"];
export type FoundVideoList = "new" | "dismissed" | "sign_in_required";

export const foundVideoKeys = {
  all: ["found-videos"] as const,
  list: (status: FoundVideoList) => ["found-videos", status] as const,
};

/** New GTA VI videos waiting for a decision (scan or dismiss), or the ones the user dismissed. */
export function useFoundVideos(status: FoundVideoList = "new") {
  return useQuery({
    queryKey: foundVideoKeys.list(status),
    queryFn: () => call(api.GET("/api/v1/videos/found", { params: { query: { status } } })),
  });
}
