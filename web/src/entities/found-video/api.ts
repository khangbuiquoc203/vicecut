import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type FoundVideo = Schemas["FoundVideoOut"];

export const foundVideoKeys = {
  all: ["found-videos"] as const,
};

/** New GTA VI videos waiting for a decision (scan or dismiss), newest first. */
export function useFoundVideos() {
  return useQuery({
    queryKey: foundVideoKeys.all,
    queryFn: () => call(api.GET("/api/v1/videos/found")),
  });
}
