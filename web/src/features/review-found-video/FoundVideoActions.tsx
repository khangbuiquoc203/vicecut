import type { FoundVideo } from "@/entities/found-video";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import { useFoundVideoActions } from "./useFoundVideoActions";

interface FoundVideoActionsProps {
  video: FoundVideo;
  /** Told once the scan job exists: the card leaves the list, the page says where the scan is. */
  onScanned?: (video: FoundVideo, jobId: string) => void;
}

export function FoundVideoActions({ video, onScanned }: FoundVideoActionsProps) {
  const { t } = useTranslation();
  const action = useFoundVideoActions(video.video_id);
  const scan = () =>
    action.mutate("scan", {
      onSuccess: (job) => {
        if (job) onScanned?.(video, job.job_id);
      },
    });
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="primary" disabled={action.isPending} onClick={scan}>
          {t("discover.videos.scan")}
        </Button>
        <Button size="sm" variant="ghost" disabled={action.isPending} onClick={() => action.mutate("dismiss")}>
          {t("discover.videos.dismiss")}
        </Button>
      </div>
      {action.isError ? <InlineAlert>{action.error.message}</InlineAlert> : null}
    </div>
  );
}
