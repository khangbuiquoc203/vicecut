import { useMutation, useQueryClient } from "@tanstack/react-query";

import { channelKeys } from "@/entities/channel";
import { api, call } from "@/shared/api";

export interface AddChannelInput {
  ref: string;
  name: string;
}

/** Follow a streamer by @handle, channel link or UC… id. */
export function useAddChannel() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ ref, name }: AddChannelInput) =>
      call(api.POST("/api/v1/channels", { body: { ref: ref.trim(), name: name.trim() } })),
    onSuccess: () => client.invalidateQueries({ queryKey: channelKeys.all }),
  });
}
