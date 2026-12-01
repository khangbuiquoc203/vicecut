import { currentLine, jobStatusTone, jobSubject, type Job } from "@/entities/job";
import { useTranslation } from "@/shared/i18n";
import { formatDateTime, formatPercent } from "@/shared/lib";
import { Badge, ProgressBar } from "@/shared/ui";

interface JobListProps {
  rows: Job[];
  selectedId: string | null;
  onPick: (id: string) => void;
}

/** The jobs, newest first: what each works on, its state and a one-line summary. Pick one to
 * open it in the panel. A list rather than a table: it stays readable beside the panel. */
export function JobList({ rows, selectedId, onPick }: JobListProps) {
  const { t } = useTranslation();
  return (
    <ul aria-label={t("jobs.title")} className="flex flex-col divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface">
      {rows.map((job) => {
        const kind = t(`jobs.kind.${job.kind}`, { defaultValue: job.kind });
        const subject = jobSubject(job);
        const summary = job.status === "running" ? currentLine(job) : (job.error ?? job.result_ref ?? "");
        return (
          <li key={job.id}>
            <button
              type="button"
              aria-pressed={job.id === selectedId}
              onClick={() => onPick(job.id)}
              className={`flex w-full flex-col gap-1.5 px-4 py-3 text-left transition-colors duration-fast hover:bg-surface-muted focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent ${
                job.id === selectedId ? "bg-surface-muted" : ""
              }`}
            >
              <span className="flex items-center justify-between gap-3">
                <span className="min-w-0 truncate font-medium">{subject ? `${kind} · ${subject}` : kind}</span>
                <Badge tone={jobStatusTone(job.status)}>{t(`jobs.status.${job.status}`)}</Badge>
              </span>
              {job.status === "running" ? <ProgressBar value={job.progress} label={kind} /> : null}
              <span className="flex items-baseline justify-between gap-3 text-meta">
                <span className="min-w-0 truncate text-text-secondary">
                  {job.status === "running" ? formatPercent(job.progress) : ""}
                  {job.status === "running" && summary ? " · " : ""}
                  {job.error === "interrupted" ? t("jobs.failure.interruptedShort") : summary}
                </span>
                <span className="shrink-0 tabular-nums text-text-tertiary">{formatDateTime(job.created_at)}</span>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
