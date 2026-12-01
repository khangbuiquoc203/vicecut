import { Link } from "@tanstack/react-router";

import { ClipCard, useClips } from "@/entities/clip";
import { useFoundVideos } from "@/entities/found-video";
import { JobLine, useJobs } from "@/entities/job";
import { useSettings } from "@/entities/settings";
import { storageNeedsAttention, useStorage } from "@/entities/storage";
import { StorageTodo } from "@/features/storage-usage";
import { useDashboard } from "@/entities/system";
import { ScanVodDialog } from "@/features/scan-vod";
import { formatNumber } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, InlineAlert, PageHeader, Skeleton, StatCard } from "@/shared/ui";

const RECENT = 4;

export function DashboardPage() {
  const { t } = useTranslation();
  const summary = useDashboard();
  const recent = useClips([]);
  const data = summary.data;
  const running = (useJobs().data ?? []).filter((job) => job.status === "running");
  const newVideos = useFoundVideos().data?.length ?? 0;
  const paused = useSettings().data?.values.publishing?.paused === true;
  const storageTodo = storageNeedsAttention(useStorage().data);

  if (summary.isError) {
    return (
      <InlineAlert action={<Button onClick={() => void summary.refetch()}>{t("common.retry")}</Button>}>
        {t("common.loadError", { detail: summary.error.message })}
      </InlineAlert>
    );
  }
  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        title={t("dashboard.title")}
        subtitle={
          data
            ? t("dashboard.subtitle", { state: t(`engine.state.${data.engine.state}`).toLowerCase(), count: data.pending_review })
            : undefined
        }
        actions={<ScanVodDialog />}
      />
      <section aria-label={t("dashboard.title")} className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        {data ? (
          <>
            <StatCard label={t("dashboard.stats.moments")} value={formatNumber(data.moments_24h)} />
            <StatCard label={t("dashboard.stats.clips")} value={formatNumber(data.clips_total)} />
            <StatCard label={t("dashboard.stats.pending")} value={formatNumber(data.pending_review)} tone={data.pending_review ? "warning" : "default"} />
            <StatCard label={t("dashboard.stats.scheduled")} value={formatNumber(data.scheduled)} />
            <StatCard label={t("dashboard.stats.published")} value={formatNumber(data.published)} tone="success" />
            <StatCard label={t("dashboard.stats.failed")} value={formatNumber(data.failed_publications)} tone={data.failed_publications ? "danger" : "default"} />
          </>
        ) : (
          Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-24" />)
        )}
      </section>
      {running.length > 0 ? (
        <Card aria-label={t("dashboard.running")} className="flex flex-col gap-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-serif text-h2 font-medium">{t("dashboard.running")}</h2>
            <Link to="/jobs" className="text-body font-medium text-accent-strong hover:underline">
              {t("dashboard.runningDetails")}
            </Link>
          </div>
          <ul className="grid gap-4 md:grid-cols-2">
            {running.map((job) => (
              <li key={job.id}>
                <JobLine job={job} />
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
      <div className="grid items-start gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-1">
          <h2 className="font-serif text-h2 font-medium">{t("dashboard.todo")}</h2>
          <ul className="mt-4 flex flex-col gap-3 text-body">
            {data && data.pending_review > 0 ? (
              <li className="flex items-center justify-between gap-3">
                <span>{t("dashboard.todoPending", { count: data.pending_review })}</span>
                <Link to="/clips" className="font-medium text-accent-strong hover:underline">{t("dashboard.review")}</Link>
              </li>
            ) : null}
            {data && data.failed_publications > 0 ? (
              <li className="flex items-center justify-between gap-3">
                <span>{t("dashboard.todoFailed", { count: data.failed_publications })}</span>
                <Link to="/queue" className="font-medium text-accent-strong hover:underline">{t("dashboard.openQueue")}</Link>
              </li>
            ) : null}
            {paused ? (
              <li className="flex items-center justify-between gap-3">
                <span>{t("dashboard.todoPaused")}</span>
                <Link to="/queue" className="font-medium text-accent-strong hover:underline">{t("dashboard.openQueue")}</Link>
              </li>
            ) : null}
            <StorageTodo />
            {newVideos > 0 ? (
              <li className="flex items-center justify-between gap-3">
                <span>{t("dashboard.todoVideos", { count: newVideos })}</span>
                <Link to="/discover" className="font-medium text-accent-strong hover:underline">{t("dashboard.openDiscover")}</Link>
              </li>
            ) : null}
            {data && data.pending_review === 0 && data.failed_publications === 0 && newVideos === 0 && !paused && !storageTodo ? (
              <li className="text-text-secondary">{t("dashboard.todoNone")}</li>
            ) : null}
          </ul>
        </Card>
        <Card className="xl:col-span-2">
          <h2 className="font-serif text-h2 font-medium">{t("dashboard.recent")}</h2>
          <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
            {(recent.data?.pages[0]?.items ?? []).slice(0, RECENT).map((clip) => (
              <ClipCard key={clip.id} clip={clip} />
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
