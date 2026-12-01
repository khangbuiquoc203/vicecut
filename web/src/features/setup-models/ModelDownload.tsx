import type { TrackedJob } from "@/entities/job";
import { useTranslation } from "@/shared/i18n";
import { formatPercent } from "@/shared/lib";
import { Button, InlineAlert, ProgressBar } from "@/shared/ui";

export interface ModelDownloadProps {
  title: string;
  /** What is being downloaded, e.g. the model name. */
  name: string;
  hint: string;
  alreadyThere: boolean;
  job: TrackedJob;
}

/** A model that is either already on this machine or can be downloaded here, with progress. */
export function ModelDownload({ title, name, hint, alreadyThere, job }: ModelDownloadProps) {
  const { t } = useTranslation();
  const done = alreadyThere || job.finished?.status === "succeeded";
  return (
    <section aria-label={title} className="flex flex-col gap-2 rounded-md border border-border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-medium">{title}</p>
          <p className="text-meta text-text-tertiary">{name}</p>
        </div>
        {done ? (
          <span className="text-body font-medium text-success">{t("setup.models.ready")}</span>
        ) : (
          <Button size="sm" variant="primary" loading={job.running} onClick={job.start}>
            {t("setup.models.download")}
          </Button>
        )}
      </div>
      <p className="text-meta text-text-secondary">{hint}</p>
      {job.running ? (
        <div>
          <ProgressBar value={job.progress} label={title} />
          <p className="mt-1 text-meta text-text-tertiary">
            {formatPercent(job.progress)} {job.step ? `· ${job.step}` : ""}
          </p>
        </div>
      ) : null}
      {job.error ? <InlineAlert>{job.error}</InlineAlert> : null}
    </section>
  );
}
