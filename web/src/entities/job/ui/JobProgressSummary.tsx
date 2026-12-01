import { useTranslation } from "@/shared/i18n";
import { formatPercent, useNow } from "@/shared/lib";
import { ProgressBar } from "@/shared/ui";

import type { Job } from "../api";
import { describeEta, elapsedSeconds, formatSpan } from "../progress";
import { isFinished } from "../useTrackedJob";

/** The overall bar with the percentage, the time spent so far and the time left (or "Estimating…"). */
export function JobProgressSummary({ job }: { job: Job }) {
  const { t } = useTranslation();
  const finished = isFinished(job.status);
  const now = useNow(!finished);
  const eta = describeEta(job.status, job.detail);
  const elapsed = job.detail ? formatSpan(elapsedSeconds(job.detail, finished, now)) : null;

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3">
        <p className="font-serif text-h2 tabular-nums">{formatPercent(job.progress)}</p>
        <p className="text-meta text-text-secondary tabular-nums">
          {elapsed ? t("jobs.progress.elapsed", { time: elapsed }) : null}
          {eta.kind === "estimating" ? ` · ${t("jobs.progress.estimating")}` : null}
          {eta.kind === "left" ? ` · ${t("jobs.progress.left", { time: eta.text })}` : null}
        </p>
      </div>
      <ProgressBar value={job.progress} label={t("jobs.progress.overall")} />
    </div>
  );
}
