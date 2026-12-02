import { Link } from "@tanstack/react-router";
import { useState } from "react";

import { formatDateTime, formatDuration } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";

import type { Clip } from "./api";
import { ClipStatusBadge } from "./ClipStatusBadge";
import type { ClipTab } from "./status";

/** Tabs whose clips all carry the same status label: a badge on each card would repeat the tab. */
const ONE_STATUS_TABS: ReadonlySet<ClipTab> = new Set<ClipTab>(["pending", "published"]);

/** A clip in the library grid: a 9:16 still, hook, channel, score, status. ``tab`` is the
 * library tab it was opened from, so the clip page can go back to it and on to the next clip. */
export function ClipCard({ clip, tab }: { clip: Clip; tab?: ClipTab }) {
  const { t } = useTranslation();
  const meta = [clip.channel_name, clip.created_at ? formatDateTime(clip.created_at) : ""].filter(Boolean).join(" · ");
  return (
    <Link
      to="/clips/$clipId"
      params={{ clipId: clip.id }}
      search={tab ? { tab } : {}}
      className="group flex flex-col overflow-hidden rounded-lg border border-border bg-surface transition-colors duration-fast hover:border-border-strong"
    >
      <div className="relative flex aspect-[9/16] items-end overflow-hidden bg-surface-muted p-3">
        {clip.thumbnail_url ? <Still src={clip.thumbnail_url} /> : null}
        <span className="relative rounded-sm bg-surface px-2 py-0.5 text-meta font-medium tabular-nums text-text-secondary">
          {formatDuration(clip.duration_s)}
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-2 p-3">
        <p className="line-clamp-2 font-medium text-text group-hover:text-accent-strong">{clip.hook || "—"}</p>
        {meta ? <p className="text-meta text-text-tertiary">{meta}</p> : null}
        <div className="mt-auto flex flex-wrap items-center justify-between gap-2">
          {tab && ONE_STATUS_TABS.has(tab) ? null : <ClipStatusBadge status={clip.status} />}
          <span className="ml-auto whitespace-nowrap text-meta font-medium text-text-secondary">{t("clips.score", { score: clip.viral_score })}</span>
        </div>
      </div>
    </Link>
  );
}

/** The clip's still (a small JPEG, loaded when scrolled near); hidden if it cannot be made. */
function Still({ src }: { src: string }) {
  const [broken, setBroken] = useState(false);
  if (broken) return null;
  return (
    <img
      src={src}
      alt=""
      loading="lazy"
      decoding="async"
      onError={() => setBroken(true)}
      className="pointer-events-none absolute inset-0 h-full w-full object-cover"
    />
  );
}
