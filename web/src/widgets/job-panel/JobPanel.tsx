import { Link } from "@tanstack/react-router";

import {
  failedStage,
  isFinished,
  ItemList,
  jobSubject,
  JobProgressSummary,
  jobStatusTone,
  StageStepper,
  type Job,
} from "@/entities/job";
import { CancelJobButton } from "@/features/cancel-job";
import { useTranslation } from "@/shared/i18n";
import { Badge, Card, InlineAlert } from "@/shared/ui";

import { JobLog } from "./JobLog";

/** Everything about one job: overall progress, stages, moments, failure, cancel and the log. */
export function JobPanel({ job }: { job: Job }) {
  const { t } = useTranslation();
  const finished = isFinished(job.status);
  const failed = failedStage(job.detail);
  const subject = jobSubject(job);
  const makesClips = job.kind === "scan_vod" || job.kind === "rehook_clip";

  return (
    <Card className="flex flex-col gap-5" aria-label={t("jobs.panel", { name: t(`jobs.kind.${job.kind}`, { defaultValue: job.kind }) })}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <div className="flex items-center gap-3">
            <h2 className="font-serif text-h2 font-medium">{t(`jobs.kind.${job.kind}`, { defaultValue: job.kind })}</h2>
            <Badge tone={jobStatusTone(job.status)}>{t(`jobs.status.${job.status}`)}</Badge>
          </div>
          {subject ? <p className="line-clamp-2 text-body text-text-secondary">{subject}</p> : null}
        </div>
        {finished ? null : <CancelJobButton jobId={job.id} />}
      </div>
      <JobProgressSummary job={job} />
      {job.status === "failed" ? (
        <InlineAlert>
          {failed
            ? t("jobs.failure.during", { stage: t(`jobs.stage.${failed.key}`, { defaultValue: failed.key }), error: friendly(t, failed.error ?? job.error) })
            : friendly(t, job.error)}
        </InlineAlert>
      ) : null}
      {job.status === "cancelled" ? <InlineAlert tone="info">{t("jobs.failure.cancelled")}</InlineAlert> : null}
      {job.status === "succeeded" && job.result_ref ? (
        <InlineAlert tone="success">
          {job.result_ref}{" "}
          {makesClips ? (
            <Link to="/clips" className="font-medium underline">
              {t("jobs.progress.openClips")}
            </Link>
          ) : null}
        </InlineAlert>
      ) : null}
      {job.detail ? <StageStepper detail={job.detail} /> : <p className="text-meta text-text-secondary">{t("jobs.progress.waiting")}</p>}
      {job.detail && job.detail.items.length > 0 ? (
        <section className="flex flex-col gap-2">
          <h3 className="text-body font-medium">{t("jobs.progress.items")}</h3>
          <ItemList items={job.detail.items} />
        </section>
      ) : null}
      <JobLog jobId={job.id} />
    </Card>
  );
}

function friendly(t: (key: string) => string, error: string | null): string {
  if (error === "interrupted") return t("jobs.failure.interrupted");
  return error ?? t("jobs.failure.unknown");
}
