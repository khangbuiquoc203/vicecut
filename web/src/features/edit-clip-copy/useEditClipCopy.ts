import { useMutation, useQueryClient } from "@tanstack/react-query";

import { clipKeys } from "@/entities/clip";
import { publicationKeys } from "@/entities/publication";
import { api, call } from "@/shared/api";

export interface ClipCopy {
  caption: string;
  hashtags: string[];
}

/** PATCH the caption/hashtags; the server also rewrites posts still waiting. */
export function useEditClipCopy(clipId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (copy: ClipCopy) =>
      call(api.PATCH("/api/v1/clips/{clip_id}", { params: { path: { clip_id: clipId } }, body: copy })),
    onSuccess: (detail) => {
      client.setQueryData(clipKeys.detail(clipId), detail);
      void client.invalidateQueries({ queryKey: clipKeys.preview(clipId) });
      void client.invalidateQueries({ queryKey: publicationKeys.all });
    },
  });
}
