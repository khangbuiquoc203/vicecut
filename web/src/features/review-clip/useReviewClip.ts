import { useMutation, useQueryClient } from "@tanstack/react-query";

import { clipKeys } from "@/entities/clip";
import { jobKeys } from "@/entities/job";
import { publicationKeys } from "@/entities/publication";
import { systemKeys } from "@/entities/system";
import { api, call } from "@/shared/api";

type Decision = "approve" | "reject";

export function useReviewClip(clipId: string) {
  const client = useQueryClient();
  const refresh = () => {
    void client.invalidateQueries({ queryKey: clipKeys.all });
    void client.invalidateQueries({ queryKey: publicationKeys.all });
    void client.invalidateQueries({ queryKey: systemKeys.dashboard });
  };
  const decide = useMutation({
    mutationFn: (decision: Decision) => {
      const path = { params: { path: { clip_id: clipId } } };
      return call(
        decision === "approve"
          ? api.POST("/api/v1/clips/{clip_id}:approve", path)
          : api.POST("/api/v1/clips/{clip_id}:reject", path),
      );
    },
    onSuccess: refresh,
  });
  const rehook = useMutation({
    mutationFn: () => call(api.POST("/api/v1/clips/{clip_id}:rehook", { params: { path: { clip_id: clipId } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: jobKeys.all }),
  });
  const reopen = useMutation({
    mutationFn: () => call(api.POST("/api/v1/clips/{clip_id}:reopen", { params: { path: { clip_id: clipId } } })),
    onSuccess: refresh,
  });
  return { decide, rehook, reopen };
}
