import { Link } from "@tanstack/react-router";
import { ExternalLink } from "lucide-react";
import { useEffect, useState } from "react";

import { formatMegabytes } from "@/entities/job";
import { formatElapsed, useSessions, watchUrl } from "@/entities/session";
import { useSettings } from "@/entities/settings";
import { useEngine } from "@/entities/system";
import { useTranslation } from "@/shared/i18n";
import { formatNumber } from "@/shared/lib";
import { Badge, Button, Card, EmptyState, InlineAlert, PageHeader, Skeleton } from "@/shared/ui";

const TICK_MS = 30_000;

/** What the engine is recording right now and the moments it caught. */
export function LivePage() {
  const { t } = useTranslation();
  const sessions = useSessions();
  const engine = useEngine();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), TICK_MS);
    return () => window.clearInterval(timer);
  }, []);
  const rows = sessions.data ?? [];
  const running = engine.data?.state === "running";
  const liveOff = useSettings().data?.values["live"]?.["enabled"] === false;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("live.title")} subtitle={t("live.subtitle")} />
      {liveOff ? (
        <InlineAlert
          tone="info"
          action={
            <Link to="/settings/$section" params={{ section: "live" }} className="font-medium text-accent-strong hover:underline">
              {t("live.turnOn")}
            </Link>
          }
        >
          {t("live.off")}
        </InlineAlert>
      ) : null}
      {sessions.isError ? (
        <InlineAlert action={<Button onClick={() => void sessions.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: sessions.error.message })}
        </InlineAlert>
      ) : null}
      {sessions.isPending ? <Skeleton className="h-32" /> : null}
      {!sessions.isPending && rows.length === 0 && !sessions.isError ? (
        <EmptyState message={running ? t("live.emptyRunning") : t("live.emptyStopped")} />
      ) : null}
      <ul className="grid gap-4 lg:grid-cols-2">
        {rows.map((session) => (
          <li key={session.video_id}>
            <Card className="flex h-full flex-col gap-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-medium">{session.channel_name}</p>
                  <p className="truncate text-body text-text-secondary">{session.title}</p>
                </div>
                <Badge tone={session.auto_discovered ? "info" : "success"}>
                  {session.auto_discovered ? t("live.discovered") : t("live.followed")}
                </Badge>
              </div>
              <dl className="grid grid-cols-2 gap-3 text-meta sm:grid-cols-5">
                <Fact label={t("live.viewers")} value={formatNumber(session.viewers)} />
                <Fact label={t("live.recording")} value={formatElapsed(session.started_at, now)} />
                <Fact label={t("live.moments")} value={formatNumber(session.moments)} />
                <Fact label={t("live.chatRate")} value={formatNumber(Math.round(session.chat_per_min))} />
                <Fact label={t("live.buffer")} value={formatMegabytes(session.buffer_bytes)} />
              </dl>
              <a
                href={watchUrl(session.video_id)}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-1 text-meta text-text-tertiary hover:text-accent-strong"
              >
                {t("live.open")} <ExternalLink aria-hidden size={12} />
              </a>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-text-tertiary">{label}</dt>
      <dd className="mt-1 font-serif text-h3 tabular-nums">{value}</dd>
    </div>
  );
}
