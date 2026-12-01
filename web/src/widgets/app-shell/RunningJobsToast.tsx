import { Link, useRouterState } from "@tanstack/react-router";

import { JobLine, useJobs } from "@/entities/job";
import { useTranslation } from "@/shared/i18n";

const MAX_SHOWN = 2;

/** A small card in the corner while a job runs: what it is doing right now. Hidden on the Jobs page. */
export function RunningJobsToast() {
  const { t } = useTranslation();
  const jobs = useJobs();
  const path = useRouterState({ select: (state) => state.location.pathname });
  const running = (jobs.data ?? []).filter((job) => job.status === "running" || job.status === "queued");
  if (running.length === 0 || path === "/jobs") return null;
  return (
    <aside
      aria-label={t("jobs.toast.label")}
      className="fixed bottom-4 right-4 z-40 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-3 rounded-lg border border-border-strong bg-surface p-4 shadow-lg max-md:bottom-20"
    >
      {running.slice(0, MAX_SHOWN).map((job) => (
        <JobLine key={job.id} job={job} />
      ))}
      <div className="flex items-center justify-between text-meta">
        <span className="text-text-tertiary">
          {running.length > MAX_SHOWN ? t("jobs.toast.more", { count: running.length - MAX_SHOWN }) : ""}
        </span>
        <Link to="/jobs" className="font-medium text-accent-strong hover:underline">
          {t("jobs.toast.details")}
        </Link>
      </div>
    </aside>
  );
}
