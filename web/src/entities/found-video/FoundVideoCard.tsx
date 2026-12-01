import type { ReactNode } from "react";
import { ExternalLink } from "lucide-react";

import { useTranslation } from "@/shared/i18n";
import { formatNumber } from "@/shared/lib";
import { Badge, Card } from "@/shared/ui";

import { videoAge, videoLength } from "./age";
import type { FoundVideo } from "./api";

interface FoundVideoCardProps {
  video: FoundVideo;
  now: number;
  actions?: ReactNode;
}

/** A GTA VI video found on YouTube: title, channel, length, views, age, live replay or upload. */
export function FoundVideoCard({ video, now, actions }: FoundVideoCardProps) {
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
    <Card className="flex h-full flex-col justify-between gap-4">
      <div className="flex flex-col gap-2">
        <div className="flex items-start justify-between gap-3">
          <a
            href={video.url}
            target="_blank"
            rel="noreferrer noopener"
            className="line-clamp-2 font-medium text-text hover:text-accent-strong"
            title={t("discover.videos.open")}
          >
            {video.title}
            <ExternalLink aria-hidden size={12} className="ml-1 inline align-baseline" />
          </a>
          <span className="flex shrink-0 flex-wrap justify-end gap-1">
            {video.from_followed ? <Badge tone="success">{t("discover.videos.followed")}</Badge> : null}
            <Badge tone={video.was_live ? "accent" : "neutral"}>
              {video.was_live ? t("discover.videos.liveReplay") : t("discover.videos.upload")}
            </Badge>
          </span>
        </div>
        <p className="text-meta text-text-secondary">{video.channel_name}</p>
        <p className="text-meta tabular-nums text-text-tertiary">{meta}</p>
      </div>
      {actions}
    </Card>
  );
}
