import { useMutation, useQueryClient } from "@tanstack/react-query";

import { channelKeys } from "@/entities/channel";
import { api, call } from "@/shared/api";

export type SuggestionAction = "follow" | "ignore" | "block";

/** Decide about one channel the AI found: follow it, ignore it (can come back) or block it. */
export function useReviewSuggestion(channelId: string) {
  const client = useQueryClient();
  const path = { params: { path: { channel_id: channelId } } };
  return useMutation({
    mutationFn: (action: SuggestionAction) => {
      if (action === "follow") return call(api.POST("/api/v1/channels/{channel_id}:follow", path));
      if (action === "ignore") return call(api.POST("/api/v1/channels/{channel_id}:ignore", path));
      return call(api.POST("/api/v1/channels/{channel_id}:block", path));
    },
    onSuccess: () => client.invalidateQueries({ queryKey: channelKeys.all }),
  });
}
