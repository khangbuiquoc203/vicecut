import { useSearch } from "@tanstack/react-router";
import { useState } from "react";

import { JOBS_MAX, JOBS_PAGE, useJobs, type Job } from "@/entities/job";
import { ScanVodDialog } from "@/features/scan-vod";
import { useTranslation } from "@/shared/i18n";
import { Button, EmptyState, InlineAlert, PageHeader, Skeleton, Tabs } from "@/shared/ui";
import { JobPanel } from "@/widgets/job-panel";

import { JobList } from "./JobList";

const FILTERS = ["clips", "all"] as const;
type Filter = (typeof FILTERS)[number];
/** The jobs that make or change clips; searches, checks and downloads are under "All". */
const CLIP_KINDS = new Set(["scan_vod", "rehook_clip"]);

function isFilter(value: string): value is Filter {
  return FILTERS.some((filter) => filter === value);
}

/** Jobs with live progress (SSE `job.*`); pick one to see its stages, moments and log. */
export function JobsPage() {
  const { t } = useTranslation();
  const [limit, setLimit] = useState(JOBS_PAGE);
  const jobs = useJobs(limit);
  const search: { job?: unknown } = useSearch({ strict: false });
  const wanted = typeof search.job === "string" ? search.job : null; // "Open job" links
  const [filter, setFilter] = useState<Filter>(wanted ? "all" : "clips");
  const [picked, setPicked] = useState<string | null>(wanted);
  const all = jobs.data ?? [];
  const rows = filter === "all" ? all : all.filter((job) => CLIP_KINDS.has(job.kind));
  const selected = pick(rows, picked);

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("jobs.title")} actions={<ScanVodDialog />} />
      <Tabs
        label={t("jobs.filter.label")}
        items={FILTERS.map((value) => ({ value, label: t(`jobs.filter.${value}`) }))}
        value={filter}
        onValueChange={(value) => isFilter(value) && setFilter(value)}
      />
      {jobs.isError ? (
        <InlineAlert action={<Button onClick={() => void jobs.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: jobs.error.message })}
        </InlineAlert>
      ) : null}
      {jobs.isPending ? <Skeleton className="h-48" /> : null}
      {!jobs.isPending && rows.length === 0 && !jobs.isError ? <EmptyState message={t("jobs.empty")} /> : null}
      {rows.length > 0 ? (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_32rem]">
          <JobList rows={rows} selectedId={selected?.id ?? null} onPick={setPicked} />
          {selected ? (
            // Kept in view on wide screens while a long list scrolls beside it.
            <div className="xl:sticky xl:top-6">
              <JobPanel key={selected.id} job={selected} />
            </div>
          ) : null}
        </div>
      ) : null}
      {all.length >= limit && limit < JOBS_MAX ? (
        <div className="flex justify-center">
          <Button loading={jobs.isFetching} onClick={() => setLimit(Math.min(limit + JOBS_PAGE, JOBS_MAX))}>
            {t("jobs.more")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}

/** The job the user picked; until then the one running (else the newest). */
function pick(rows: Job[], picked: string | null): Job | null {
  return rows.find((job) => job.id === picked) ?? rows.find((job) => job.status === "running") ?? rows[0] ?? null;
}
