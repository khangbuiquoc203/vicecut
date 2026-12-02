import { Link } from "@tanstack/react-router";

import { publicationStatusTone, usePublications } from "@/entities/publication";
import { PublicationActions } from "@/features/manage-publication";
import { PausePosting } from "@/features/pause-posting";
import { formatDateTime } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Badge, Button, DataTable, EmptyState, InlineAlert, PageHeader, Skeleton, type Column } from "@/shared/ui";

type Key = "clip" | "account" | "status" | "created" | "result" | "actions";
const KEYS: readonly Key[] = ["clip", "account", "status", "created", "result", "actions"];

/** The publication queue and history as one table. */
export function QueuePage() {
  const { t } = useTranslation();
  const publications = usePublications();
  const rows = publications.data ?? [];
  const columns: Column<Key>[] = KEYS.map((key) => ({ key, header: t(`queue.columns.${key}`) }));

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("queue.title")} subtitle={t("queue.subtitle")} />
      <PausePosting />
      {publications.isError ? (
        <InlineAlert action={<Button onClick={() => void publications.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: publications.error.message })}
        </InlineAlert>
      ) : null}
      {publications.isPending ? <Skeleton className="h-48" /> : null}
      {!publications.isPending && rows.length === 0 && !publications.isError ? <EmptyState message={t("queue.empty")} /> : null}
      {rows.length > 0 ? (
        <DataTable
          label={t("queue.title")}
          columns={columns}
          rows={rows.map((row) => ({
            key: row.id,
            cells: {
              clip: (
                <Link to="/clips/$clipId" params={{ clipId: row.clip_id }} className="line-clamp-1 font-medium hover:text-accent-strong">
                  {row.caption.split("\n")[0] || row.clip_id}
                </Link>
              ),
              account: <span className="text-text-secondary">@{row.account}</span>,
              status: <Badge tone={publicationStatusTone(row.status)}>{t(`queue.status.${row.status}`, { defaultValue: row.status })}</Badge>,
              created: <span className="whitespace-nowrap text-text-secondary">{formatDateTime(row.created_at)}</span>,
              result: <span className="text-meta text-text-secondary">{row.error ?? row.remote_ref ?? "—"}</span>,
              actions: <PublicationActions publication={row} />,
            },
          }))}
        />
      ) : null}
    </div>
  );
}
