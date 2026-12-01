import { useMutation, useQueryClient } from "@tanstack/react-query";

import { channelKeys } from "@/entities/channel";
import { api, ApiError, call } from "@/shared/api";

export type ChannelAction = "follow" | "pause" | "block";

/** Follow / pause / block, priority and removal of one channel. */
export function useManageChannel(channelId: string) {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: channelKeys.all });
  const path = { params: { path: { channel_id: channelId } } };

  const setStatus = useMutation({
    mutationFn: (action: ChannelAction) => {
      if (action === "follow") return call(api.POST("/api/v1/channels/{channel_id}:follow", path));
      if (action === "pause") return call(api.POST("/api/v1/channels/{channel_id}:pause", path));
      return call(api.POST("/api/v1/channels/{channel_id}:block", path));
    },
    onSuccess: refresh,
  });
  const setPriority = useMutation({
    mutationFn: (priority: number) => call(api.PATCH("/api/v1/channels/{channel_id}", { ...path, body: { priority } })),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: async () => {
      const { response } = await api.DELETE("/api/v1/channels/{channel_id}", path);
      if (!response.ok) throw new ApiError(response.status, response.statusText, "");
    },
    onSuccess: refresh,
  });
  return { setStatus, setPriority, remove };
}
