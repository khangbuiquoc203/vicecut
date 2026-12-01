import type { Channel } from "@/entities/channel";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

import { useReviewSuggestion } from "./useReviewSuggestion";

/** Follow a channel the user had put aside ("Not now"). */
export function FollowButton({ channel }: { channel: Channel }) {
  const { t } = useTranslation();
  const review = useReviewSuggestion(channel.id);
  return (
    <div className="flex flex-col items-end gap-1">
      <Button size="sm" loading={review.isPending} onClick={() => review.mutate("follow")}>
        {t("discover.actions.follow")}
      </Button>
      {review.isError ? <p role="alert" className="text-meta text-danger">{review.error.message}</p> : null}
    </div>
  );
}
