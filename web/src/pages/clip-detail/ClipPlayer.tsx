import { forwardRef } from "react";

import type { ClipDetail } from "@/entities/clip";
import { useTranslation } from "@/shared/i18n";
import { Skeleton } from "@/shared/ui";

/** The 9:16 clip, kept in view on wide screens while the copy beside it is read and edited. */
export const ClipPlayer = forwardRef<HTMLVideoElement, { clip: ClipDetail | undefined }>(function ClipPlayer({ clip }, ref) {
  const { t } = useTranslation();
  return (
    <div className="mx-auto w-full max-w-[360px] lg:sticky lg:top-6 lg:self-start">
      {clip?.media_url ? (
        <video
          ref={ref}
          key={clip.media_url}
          src={clip.media_url}
          controls
          playsInline
          preload="metadata"
          aria-label={t("clip.videoLabel", { hook: clip.hook })}
          aria-keyshortcuts="j k l"
          className="aspect-[9/16] w-full rounded-lg border border-border bg-text"
        />
      ) : (
        <div className="flex aspect-[9/16] w-full items-center justify-center rounded-lg border border-border bg-surface-muted text-meta text-text-tertiary">
          {clip ? t("clips.noVideo") : <Skeleton className="h-full w-full" />}
        </div>
      )}
    </div>
  );
});
