import { ExternalLink } from "lucide-react";

import { sourceUrl, type ClipDetail } from "@/entities/clip";
import { formatDuration } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Card, DetailList, ProgressBar, type Detail } from "@/shared/ui";

/** Why the AI picked the moment: its score, the chat's, its reason, and where it was cut from. */
export function WhyCard({ clip }: { clip: ClipDetail }) {
  const { t } = useTranslation();
  const url = sourceUrl(clip.video_id, clip.window_start_s);
  const details: Detail[] = [
    { label: t("clip.reason"), value: clip.reason || "—" },
    ...(clip.chat_score !== null ? [{ label: t("clip.chat"), value: <span className="tabular-nums">{clip.chat_score.toFixed(2)}</span> }] : []),
    ...(url
      ? [
          {
            label: t("clip.from"),
            value: (
              <a href={url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 font-medium text-accent-strong hover:underline">
                {t("clip.source", { at: formatDuration(clip.window_start_s ?? 0) })} <ExternalLink aria-hidden size={12} />
              </a>
            ),
          },
        ]
      : []),
  ];
  return (
    <Card aria-label={t("clip.aiScore")}>
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-medium">{t("clip.aiScore")}</h2>
        <span className="font-serif text-h2 tabular-nums">{clip.viral_score}/10</span>
      </div>
      <div className="mb-4 mt-3">
        <ProgressBar value={clip.viral_score / 10} label={t("clip.aiScore")} />
      </div>
      <DetailList items={details} />
    </Card>
  );
}
