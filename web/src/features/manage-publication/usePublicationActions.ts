import { useMutation, useQueryClient } from "@tanstack/react-query";

import { clipKeys } from "@/entities/clip";
import { publicationKeys } from "@/entities/publication";
import { systemKeys } from "@/entities/system";
import { api, call } from "@/shared/api";

export type PublicationAction = "retry" | "release";

/** Retry a failed post (its clip goes back to Scheduled) or release a held one into the queue. */
export function usePublicationActions(publicationId: string) {
  const client = useQueryClient();
  const path = { params: { path: { publication_id: publicationId } } };
  return useMutation({
    mutationFn: (action: PublicationAction) =>
      call(
        action === "retry"
          ? api.POST("/api/v1/publications/{publication_id}:retry", path)
          : api.POST("/api/v1/publications/{publication_id}:release", path),
      ),
    onSuccess: () => {
      for (const key of [publicationKeys.all, clipKeys.all, systemKeys.dashboard]) {
        void client.invalidateQueries({ queryKey: key });
      }
    },
  });
}
