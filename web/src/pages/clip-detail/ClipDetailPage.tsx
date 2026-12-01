import { Link, useSearch } from "@tanstack/react-router";
import { ArrowLeft, ArrowRight, ExternalLink } from "lucide-react";

import { CLIP_TABS, ClipStatusBadge, clipTab, nextClipId, sourceUrl, useClip, useClips } from "@/entities/clip";
import { ClipCopyCard } from "@/features/edit-clip-copy";
import { ReviewActions } from "@/features/review-clip";
import { formatDateTime, formatDuration } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, InlineAlert, ProgressBar, Skeleton } from "@/shared/ui";

/** The most important screen: watch the clip, read the AI's reasons, decide. */
export function ClipDetailPage({ clipId }: { clipId: string }) {
  const { t } = useTranslation();
  const clip = useClip(clipId);
  const tab = clipTab(useSearch({ strict: false }));
  const inTab = useClips(CLIP_TABS[tab]).data?.pages.flatMap((page) => page.items.map((item) => item.id)) ?? [];
  const next = nextClipId(inTab, clipId);
  const search = tab === "pending" ? {} : { tab };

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
          <Link to="/clips/$clipId" params={{ clipId: next }} search={search} className="inline-flex items-center gap-2 text-accent-strong hover:underline">
            {t("clip.next")} <ArrowRight aria-hidden size={16} />
          </Link>
        ) : null}
      </nav>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,360px)_1fr]">
        <div className="mx-auto w-full max-w-[360px]">
          {data?.media_url ? (
            <video
              key={data.media_url}
              src={data.media_url}
              controls
              playsInline
              preload="metadata"
              aria-label={t("clip.videoLabel", { hook: data.hook })}
              className="aspect-[9/16] w-full rounded-lg border border-border bg-text"
            />
          ) : (
            <div className="flex aspect-[9/16] w-full items-center justify-center rounded-lg border border-border bg-surface-muted text-meta text-text-tertiary">
              {data ? t("clips.noVideo") : <Skeleton className="h-full w-full" />}
            </div>
          )}
        </div>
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
              <Card>
                <div className="flex items-center justify-between gap-4">
                  <h2 className="font-medium">{t("clip.aiScore")}</h2>
                  <span className="font-serif text-h2 tabular-nums">{data.viral_score}/10</span>
                </div>
                <div className="mt-3">
                  <ProgressBar value={data.viral_score / 10} label={t("clip.aiScore")} />
                </div>
                {data.chat_score !== null ? (
                  <p className="mt-3 text-meta text-text-tertiary">{t("clip.chatScore", { score: data.chat_score.toFixed(2) })}</p>
                ) : null}
                <p className="mt-4 text-body">
                  <span className="font-medium">{t("clip.reason")}: </span>
                  {data.reason || "—"}
                </p>
                <SourceLink videoId={data.video_id} startS={data.window_start_s} />
              </Card>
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

/** Where the clip was cut from, to check its context before deciding. */
function SourceLink({ videoId, startS }: { videoId: string; startS: number | null }) {
  const { t } = useTranslation();
  const url = sourceUrl(videoId, startS);
  if (!url) return null;
  return (
    <a href={url} target="_blank" rel="noreferrer noopener" className="mt-3 inline-flex items-center gap-1 text-meta font-medium text-accent-strong hover:underline">
      {t("clip.source", { at: formatDuration(startS ?? 0) })} <ExternalLink aria-hidden size={12} />
    </a>
  );
}
