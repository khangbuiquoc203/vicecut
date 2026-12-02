import { Link, useSearch } from "@tanstack/react-router";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { useRef } from "react";

import { CLIP_TABS, ClipStatusBadge, clipTab, nextClipId, useClip, useClips } from "@/entities/clip";
import { ClipCopyCard } from "@/features/edit-clip-copy";
import { ReviewActions } from "@/features/review-clip";
import { formatDateTime, formatDuration } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert, Kbd, Skeleton } from "@/shared/ui";

import { ClipPlayer } from "./ClipPlayer";
import { usePlayerKeys } from "./usePlayerKeys";
import { WhyCard } from "./WhyCard";

/** The most important screen: watch the clip, read the AI's reasons, decide, move on. */
export function ClipDetailPage({ clipId }: { clipId: string }) {
  const { t } = useTranslation();
  const clip = useClip(clipId);
  const tab = clipTab(useSearch({ strict: false }));
  const inTab = useClips(CLIP_TABS[tab]).data?.pages.flatMap((page) => page.items.map((item) => item.id)) ?? [];
  const next = nextClipId(inTab, clipId);
  const search = tab === "pending" ? {} : { tab };
  const video = useRef<HTMLVideoElement>(null);
  usePlayerKeys(video, next ? { clipId: next, search } : null);

  if (clip.isError) {
    return (
      <InlineAlert action={<Button onClick={() => void clip.refetch()}>{t("common.retry")}</Button>}>
        {t("common.loadError", { detail: clip.error.message })}
      </InlineAlert>
    );
  }
  const data = clip.data;
  return (
    <div className="flex flex-col gap-6">
      <nav className="flex items-center justify-between gap-4 text-meta font-medium">
        <Link to="/clips" search={search} className="inline-flex items-center gap-2 text-text-secondary hover:text-text">
          <ArrowLeft aria-hidden size={16} /> {t("clip.backTo", { tab: t(`clips.tabs.${tab}`) })}
        </Link>
        {next ? (
          <Link to="/clips/$clipId" params={{ clipId: next }} search={search} aria-keyshortcuts="n" className="inline-flex items-center gap-2 text-accent-strong hover:underline">
            {t("clip.next")} <ArrowRight aria-hidden size={16} />
            <span aria-hidden className="max-md:hidden">
              <Kbd>N</Kbd>
            </span>
          </Link>
        ) : null}
      </nav>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,360px)_1fr]">
        <ClipPlayer ref={video} clip={data} />
        <div className="flex flex-col gap-6">
          {data ? (
            <>
              <header className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex flex-col items-start gap-2">
                  <h1 className="font-serif text-display font-medium">{data.hook || "—"}</h1>
                  <p className="text-meta text-text-tertiary">
                    {t("clip.meta", {
                      channel: data.channel_name || "—",
                      date: formatDateTime(data.created_at),
                      duration: formatDuration(data.duration_s),
                      layout: t(`clip.layout.${data.layout}`, { defaultValue: data.layout }),
                    })}
                  </p>
                  <ClipStatusBadge status={data.status} />
                </div>
                <ReviewActions clipId={data.id} status={data.status} />
              </header>
              <WhyCard clip={data} />
              <ClipCopyCard clip={data} />
            </>
          ) : (
            <Skeleton className="h-64" />
          )}
        </div>
      </div>
    </div>
  );
}
