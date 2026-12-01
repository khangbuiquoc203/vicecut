import type { Channel } from "@/entities/channel";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import { useReviewSuggestion } from "./useReviewSuggestion";

export function SuggestionActions({ channel }: { channel: Channel }) {
  const { t } = useTranslation();
  const review = useReviewSuggestion(channel.id);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="primary" disabled={review.isPending} onClick={() => review.mutate("follow")}>
          {t("discover.actions.follow")}
        </Button>
        <Button size="sm" disabled={review.isPending} onClick={() => review.mutate("ignore")}>
          {t("discover.actions.ignore")}
        </Button>
        <Button size="sm" variant="ghost" disabled={review.isPending} onClick={() => review.mutate("block")}>
          {t("discover.actions.block")}
        </Button>
      </div>
      {review.isError ? <InlineAlert>{review.error.message}</InlineAlert> : null}
    </div>
  );
}
