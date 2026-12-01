import { useTranslation } from "@/shared/i18n";
import { formatPercent } from "@/shared/lib";
import { ProgressBar } from "@/shared/ui";

import type { Job } from "../api";
import { currentLine } from "../progress";
import { jobSubject } from "../subject";

/** A running job in one line: its name, what it is doing right now and a thin bar. */
export function JobLine({ job }: { job: Job }) {
  const { t } = useTranslation();
  const kind = t(`jobs.kind.${job.kind}`, { defaultValue: job.kind });
  const subject = jobSubject(job);
  const name = subject ? `${kind} · ${subject}` : kind;
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <p className="truncate text-body font-medium">{name}</p>
        <p className="shrink-0 text-meta tabular-nums text-text-secondary">{formatPercent(job.progress)}</p>
      </div>
      <p className="truncate text-meta text-text-secondary">{currentLine(job) || t(`jobs.status.${job.status}`)}</p>
      <ProgressBar value={job.progress} label={name} />
    </div>
  );
}
