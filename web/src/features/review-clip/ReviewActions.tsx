import { useEffect } from "react";

import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import { useReviewClip } from "./useReviewClip";

const REVIEWABLE = new Set(["rendered", "pending_review"]);

/** Approve (primary) / reject / rewrite hook. Shortcuts: A approve, R reject. */
export function ReviewActions({ clipId, status }: { clipId: string; status: string }) {
  const { t } = useTranslation();
  const { decide, rehook } = useReviewClip(clipId);
  const reviewable = REVIEWABLE.has(status);

  useEffect(() => {
    if (!reviewable) return undefined;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target;
      if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) return;
      if (event.key === "a") decide.mutate("approve");
      if (event.key === "r") decide.mutate("reject");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [reviewable, decide]);

  return (
    <div className="flex flex-col items-end gap-3">
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" loading={rehook.isPending} disabled={!reviewable} onClick={() => rehook.mutate()}>
          {t("clip.rehook")}
        </Button>
        <Button variant="danger" disabled={!reviewable} onClick={() => decide.mutate("reject")} aria-keyshortcuts="r">
          {t("clip.reject")}
        </Button>
        <Button
          variant="primary"
          disabled={!reviewable}
          loading={decide.isPending}
          onClick={() => decide.mutate("approve")}
          aria-keyshortcuts="a"
        >
          {t("clip.approve")}
        </Button>
      </div>
      {decide.isSuccess ? (
        <InlineAlert tone="success">{decide.data.status === "rejected" ? t("clip.rejectedDone") : t("clip.approved")}</InlineAlert>
      ) : null}
      {rehook.isSuccess ? <InlineAlert tone="info">{t("clip.rehookQueued")}</InlineAlert> : null}
      {decide.isError ? <InlineAlert>{decide.error.message}</InlineAlert> : null}
    </div>
  );
}
