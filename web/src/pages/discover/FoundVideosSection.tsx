import { useState } from "react";

import {
  arrangeVideos,
  FoundVideoRow,
  isVideoKind,
  isVideoSort,
  useFoundVideos,
  VIDEO_KINDS,
  VIDEO_SORTS,
  type VideoKind,
  type VideoSort,
} from "@/entities/found-video";
import { JobLink } from "@/entities/job";
import { FoundVideoActions, SearchVideosButton } from "@/features/review-found-video";
import { useTranslation } from "@/shared/i18n";
import { useNow } from "@/shared/lib";
import { Button, EmptyState, InlineAlert, SegmentedControl, Select, Skeleton } from "@/shared/ui";

const PAGE = 12;

/** ADR 0008: this week's GTA VI videos, the most watched first; the user scans the ones worth
 * clips. A search finds a hundred or more, so they come a page at a time. */
export function FoundVideosSection() {
  const { t } = useTranslation();
  const videos = useFoundVideos();
  const now = useNow(true, 60_000);
  const [sort, setSort] = useState<VideoSort>("trending");
  const [kind, setKind] = useState<VideoKind>("all");
  const [shown, setShown] = useState(PAGE);
  const [started, setStarted] = useState<{ title: string; jobId: string } | null>(null);
  const all = videos.data ?? [];
  const rows = arrangeVideos(all, sort, kind);
  return (
    <section aria-labelledby="found-videos" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="found-videos" className="font-serif text-h3 font-medium">
            {t("discover.videos.title")}
          </h2>
          <p className="text-body text-text-secondary">{t("discover.videos.subtitle", { count: all.length })}</p>
        </div>
        <SearchVideosButton />
      </div>
      {all.length > 0 ? (
        <div className="flex flex-wrap items-center gap-3">
          <SegmentedControl
            label={t("discover.videos.kindLabel")}
            value={kind}
            segments={VIDEO_KINDS.map((value) => ({ value, label: t(`discover.videos.kind.${value}`) }))}
            onChange={(value) => {
              if (!isVideoKind(value)) return;
              setKind(value);
              setShown(PAGE);
            }}
          />
          <Select
            aria-label={t("discover.videos.sortLabel")}
            value={sort}
            options={VIDEO_SORTS.map((value) => ({ value, label: t(`discover.videos.sort.${value}`) }))}
            onChange={(value) => isVideoSort(value) && setSort(value)}
          />
        </div>
      ) : null}
      {started ? (
        <InlineAlert tone="success" action={<JobLink jobId={started.jobId} />}>
          {t("discover.videos.scanning", { title: started.title })}
        </InlineAlert>
      ) : null}
      {videos.isError ? (
        <InlineAlert action={<Button onClick={() => void videos.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: videos.error.message })}
        </InlineAlert>
      ) : null}
      {videos.isPending ? <Skeleton className="h-32" /> : null}
      {!videos.isPending && rows.length === 0 && !videos.isError ? <EmptyState message={t("discover.videos.empty")} /> : null}
      <ul className={rows.length > 0 ? "divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface" : "hidden"}>
        {rows.slice(0, shown).map((video) => (
          <li key={video.video_id}>
            <FoundVideoRow video={video} now={now} actions={<FoundVideoActions video={video} onScanned={(v, jobId) => setStarted({ title: v.title, jobId })} />} />
          </li>
        ))}
      </ul>
      {rows.length > shown ? (
        <div className="flex justify-center">
          <Button onClick={() => setShown(shown + PAGE)}>{t("discover.videos.more", { count: rows.length - shown })}</Button>
        </div>
      ) : null}
    </section>
  );
}
