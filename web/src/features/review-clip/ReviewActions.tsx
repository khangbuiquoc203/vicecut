import { useEffect } from "react";

import { useTranslation } from "@/shared/i18n";
import { isPlainShortcut } from "@/shared/lib";
import { Button, InlineAlert, Kbd } from "@/shared/ui";

import { useReviewClip } from "./useReviewClip";

const REVIEWABLE = new Set(["rendered", "pending_review"]);

/** Approve (primary) / reject / rewrite hook; a rejection can be undone. Shortcuts: A approve,
 * R reject (plain keys only: Ctrl+R still reloads the page, Ctrl+A still selects all). */
export function ReviewActions({ clipId, status }: { clipId: string; status: string }) {
  const { t } = useTranslation();
  const { decide, rehook, reopen } = useReviewClip(clipId);
  const reviewable = REVIEWABLE.has(status);
  const undo = () => reopen.mutate(undefined, { onSuccess: () => decide.reset() });

  useEffect(() => {
    if (!reviewable) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (!isPlainShortcut(event)) return;
      if (event.key === "a") decide.mutate("approve");
      if (event.key === "r") decide.mutate("reject");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [reviewable, decide]);

  const error = decide.error ?? rehook.error ?? reopen.error;
  return (
    <div className="flex flex-col items-end gap-3">
      {status === "rejected" ? (
        <Button loading={reopen.isPending} onClick={undo}>
          {t("clip.reopen")}
        </Button>
      ) : (
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" loading={rehook.isPending} disabled={!reviewable} onClick={() => rehook.mutate()}>
            {t("clip.rehook")}
          </Button>
          <Button variant="danger" disabled={!reviewable || decide.isPending} onClick={() => decide.mutate("reject")} aria-keyshortcuts="r">
            {t("clip.reject")}
            {reviewable ? <KeyHint letter="R" /> : null}
          </Button>
          <Button variant="primary" disabled={!reviewable} loading={decide.isPending} onClick={() => decide.mutate("approve")} aria-keyshortcuts="a">
            {t("clip.approve")}
            {reviewable ? <KeyHint letter="A" /> : null}
          </Button>
        </div>
      )}
      {decide.data?.status === "rejected" ? (
        <InlineAlert tone="success" action={<Button size="sm" loading={reopen.isPending} onClick={undo}>{t("clip.undo")}</Button>}>
          {t("clip.rejectedDone")}
        </InlineAlert>
      ) : null}
      {decide.isSuccess && decide.data.status !== "rejected" ? <InlineAlert tone="success">{t("clip.approved")}</InlineAlert> : null}
      {reopen.isSuccess ? <InlineAlert tone="info">{t("clip.reopened")}</InlineAlert> : null}
      {rehook.isSuccess ? <InlineAlert tone="info">{t("clip.rehookQueued")}</InlineAlert> : null}
      {error ? <InlineAlert>{error.message}</InlineAlert> : null}
    </div>
  );
}

/** The key that does the same, shown on wide screens; the button's name stays its words. */
function KeyHint({ letter }: { letter: string }) {
  return (
    <span aria-hidden className="max-md:hidden">
      <Kbd>{letter}</Kbd>
    </span>
  );
}
