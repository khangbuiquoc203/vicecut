import { useMutation, useQueryClient } from "@tanstack/react-query";

import { foundVideoKeys } from "@/entities/found-video";
import { jobKeys } from "@/entities/job";
import { api, call, callEmpty } from "@/shared/api";

export type FoundVideoAction = "scan" | "dismiss";

/** Decide about one found video: scan it (a scan job starts) or dismiss it (it is not shown again). */
export function useFoundVideoActions(videoId: string) {
  const client = useQueryClient();
  const path = { params: { path: { video_id: videoId } } };
  return useMutation({
    /** The scan job (null after a dismiss). */
    mutationFn: async (action: FoundVideoAction) => {
      if (action === "scan") return call(api.POST("/api/v1/videos/found/{video_id}:scan", { ...path, body: {} }));
      await callEmpty(api.POST("/api/v1/videos/found/{video_id}:dismiss", path));
      return null;
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: foundVideoKeys.all });
      await client.invalidateQueries({ queryKey: jobKeys.all });
    },
  });
}

/** Run a search now (a job; the list refreshes when the job's events arrive or on the next visit). */
export function useSearchVideos() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => call(api.POST("/api/v1/videos:search")),
    onSuccess: () => client.invalidateQueries({ queryKey: jobKeys.all }),
  });
}
