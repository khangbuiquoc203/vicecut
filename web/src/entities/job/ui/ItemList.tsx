import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";
import { Badge, type Tone } from "@/shared/ui";

import type { JobItem } from "../progress";

const TONES: Record<JobItem["status"], Tone> = {
  pending: "neutral",
  running: "info",
  done: "success",
  rejected: "warning",
  failed: "danger",
  skipped: "neutral",
};

/** One row per candidate moment of a multi-clip job: when, how it went, link to the clip, why not. */
export function ItemList({ items }: { items: JobItem[] }) {
  const { t } = useTranslation();
  if (items.length === 0) return null;
  return (
    <ul aria-label={t("jobs.progress.items")} className="flex flex-col divide-y divide-border rounded-md border border-border">
      {items.map((item) => (
        <li key={item.key} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-3 py-2">
          <div className="min-w-0">
            <p className="text-body tabular-nums">{item.label}</p>
            {item.reason ? <p className="text-meta text-text-secondary">{item.reason}</p> : null}
          </div>
          <div className="flex items-center gap-3">
            {item.clip_id ? (
              <Link to="/clips/$clipId" params={{ clipId: item.clip_id }} className="text-meta font-medium text-accent-strong hover:underline">
                {t("jobs.progress.openClip")}
              </Link>
            ) : null}
            <Badge tone={TONES[item.status]}>{t(`jobs.itemStatus.${item.status}`)}</Badge>
          </div>
        </li>
      ))}
    </ul>
  );
}
