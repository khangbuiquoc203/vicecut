import type { ReactNode } from "react";
import { ExternalLink } from "lucide-react";

import { useTranslation } from "@/shared/i18n";
import { formatNumber } from "@/shared/lib";
import { Badge } from "@/shared/ui";

import { videoAge, videoLength } from "./age";
import type { FoundVideo } from "./api";

interface FoundVideoRowProps {
  video: FoundVideo;
  now: number;
  actions?: ReactNode;
}

/** A GTA VI video found on YouTube, as one row of a list: title, channel, length, views, age,
 * live replay or upload, and its actions at the end of the row. */
export function FoundVideoRow({ video, now, actions }: FoundVideoRowProps) {
  const { t } = useTranslation();
  const age = videoAge(video.published_at, now);
  const when = "days" in age ? t("discover.videos.ageDays", { days: age.days }) : t("discover.videos.age", { hours: age.hours });
  const meta = [
    videoLength(video.duration_s),
    t("discover.videos.views", { n: formatNumber(video.views) }),
    t("discover.videos.perHour", { n: formatNumber(Math.round(video.views_per_hour)) }),
    when,
  ].join(" · ");
  return (
    <article className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-4 py-4">
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <a
            href={video.url}
            target="_blank"
            rel="noreferrer noopener"
            className="min-w-0 font-medium text-text hover:text-accent-strong"
            title={t("discover.videos.open")}
          >
            {video.title}
            <ExternalLink aria-hidden size={12} className="ml-1 inline align-baseline" />
          </a>
          <Badge tone={video.was_live ? "accent" : "neutral"}>{video.was_live ? t("discover.videos.liveReplay") : t("discover.videos.upload")}</Badge>
          {video.from_followed ? <Badge tone="success">{t("discover.videos.followed")}</Badge> : null}
        </div>
        <p className="text-meta text-text-secondary">
          {video.channel_name} · <span className="tabular-nums">{meta}</span>
        </p>
      </div>
      {actions}
    </article>
  );
}
