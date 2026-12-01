import { useMutation, useQueryClient } from "@tanstack/react-query";

import { foundVideoKeys } from "@/entities/found-video";
import { api, callEmpty } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

/** Undo a dismiss: the video is back among the new ones. */
export function RestoreVideoButton({ videoId }: { videoId: string }) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const restore = useMutation({
    mutationFn: () => callEmpty(api.POST("/api/v1/videos/found/{video_id}:restore", { params: { path: { video_id: videoId } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: foundVideoKeys.all }),
  });
  return (
    <div className="flex flex-col items-end gap-1">
      <Button size="sm" loading={restore.isPending} onClick={() => restore.mutate()}>
        {t("discover.hidden.restore")}
      </Button>
      {restore.isError ? <p role="alert" className="text-meta text-danger">{restore.error.message}</p> : null}
    </div>
  );
}
