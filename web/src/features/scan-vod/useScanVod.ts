import { useMutation, useQueryClient } from "@tanstack/react-query";

import { jobKeys } from "@/entities/job";
import { api, call } from "@/shared/api";

export interface ScanInput {
  url: string;
  /** ``null``: the scan aims for the "clips per hour of video" setting. */
  maxClips: number | null;
}

export function useScanVod() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ url, maxClips }: ScanInput) =>
      call(api.POST("/api/v1/scans", { body: { url: url.trim(), max_clips: maxClips } })),
    onSuccess: () => client.invalidateQueries({ queryKey: jobKeys.all }),
  });
}
