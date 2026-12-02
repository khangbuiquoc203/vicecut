import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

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

const RECENT = 6;
const LINK = "font-medium text-accent-strong hover:underline";

/** What needs you first, then what is running, the latest clips, and the totals last. */
export function DashboardPage() {
  const { t } = useTranslation();
  const summary = useDashboard();
  const recent = useClips([]);
  const data = summary.data;
  const running = (useJobs().data ?? []).filter((job) => job.status === "running");

  if (summary.isError) {
    return (
      <InlineAlert action={<Button onClick={() => void summary.refetch()}>{t("common.retry")}</Button>}>
        {t("common.loadError", { detail: summary.error.message })}
      </InlineAlert>
    );
  }
  return (
    <div className="flex flex-col gap-10">
      <PageHeader title={t("dashboard.title")} actions={<ScanVodDialog />} />
      <TodoList pending={data?.pending_review ?? 0} failed={data?.failed_publications ?? 0} loaded={Boolean(data)} />
      {running.length > 0 ? (
        <section aria-label={t("dashboard.running")} className="flex flex-col gap-4">
          <SectionHeading title={t("dashboard.running")} link={<Link to="/jobs" className={LINK}>{t("dashboard.runningDetails")}</Link>} />
          <ul className="grid gap-4 md:grid-cols-2">
            {running.map((job) => (
              <li key={job.id}>
                <JobLine job={job} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section aria-label={t("dashboard.recent")} className="flex flex-col gap-4">
        <SectionHeading title={t("dashboard.recent")} link={<Link to="/clips" className={LINK}>{t("dashboard.allClips")}</Link>} />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
          {(recent.data?.pages[0]?.items ?? []).slice(0, RECENT).map((clip) => (
            <ClipCard key={clip.id} clip={clip} />
          ))}
        </div>
      </section>
      <section aria-label={t("dashboard.stats.label")} className="grid grid-cols-2 gap-6 border-t border-border pt-6 sm:grid-cols-3 xl:grid-cols-6">
        {data ? (
          <>
            <StatCard label={t("dashboard.stats.moments")} value={formatNumber(data.moments_24h)} />
            <StatCard label={t("dashboard.stats.clips")} value={formatNumber(data.clips_total)} />
            <StatCard label={t("dashboard.stats.pending")} value={formatNumber(data.pending_review)} />
            <StatCard label={t("dashboard.stats.scheduled")} value={formatNumber(data.scheduled)} />
            <StatCard label={t("dashboard.stats.published")} value={formatNumber(data.published)} />
            <StatCard label={t("dashboard.stats.failed")} value={formatNumber(data.failed_publications)} tone={data.failed_publications ? "danger" : "default"} />
          </>
        ) : (
          Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-14" />)
        )}
      </section>
    </div>
  );
}

function SectionHeading({ title, link }: { title: string; link: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <h2 className="font-serif text-h2 font-medium">{title}</h2>
      {link}
    </div>
  );
}

/** The one place on the dashboard with weight: what is waiting for you, each with where to go. */
function TodoList({ pending, failed, loaded }: { pending: number; failed: number; loaded: boolean }) {
  const { t } = useTranslation();
  const newVideos = useFoundVideos().data?.length ?? 0;
  const paused = useSettings().data?.values.publishing?.paused === true;
  const storageTodo = storageNeedsAttention(useStorage().data);
  const nothing = loaded && pending === 0 && failed === 0 && newVideos === 0 && !paused && !storageTodo;
  return (
    <Card aria-labelledby="dashboard-todo">
      <h2 id="dashboard-todo" className="font-serif text-h2 font-medium">{t("dashboard.todo")}</h2>
      <ul className="mt-2 flex flex-col text-body">
        {pending > 0 ? <Todo to="/clips" text={t("dashboard.todoPending", { count: pending })} action={t("dashboard.review")} /> : null}
        {failed > 0 ? <Todo to="/queue" text={t("dashboard.todoFailed", { count: failed })} action={t("dashboard.openQueue")} /> : null}
        {paused ? <Todo to="/queue" text={t("dashboard.todoPaused")} action={t("dashboard.openQueue")} /> : null}
        <StorageTodo />
        {newVideos > 0 ? <Todo to="/discover" text={t("dashboard.todoVideos", { count: newVideos })} action={t("dashboard.openDiscover")} /> : null}
        {nothing ? <li className="py-3 text-text-secondary">{t("dashboard.todoNone")}</li> : null}
      </ul>
    </Card>
  );
}

/** One thing waiting, the whole row a link to where it is done. */
function Todo({ to, text, action }: { to: "/clips" | "/queue" | "/discover"; text: string; action: string }) {
  return (
    <li>
      <Link to={to} className="group -mx-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 rounded-md px-3 py-3 hover:bg-surface-muted">
        <span>{text}</span>
        <span className="inline-flex items-center gap-1 font-medium text-accent-strong">
          {action}
          <ChevronRight aria-hidden size={16} className="transition-transform duration-fast group-hover:translate-x-0.5" />
        </span>
      </Link>
    </li>
  );
}
