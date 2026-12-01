import { Link } from "@tanstack/react-router";

import { publicationStatusTone, usePublications } from "@/entities/publication";
import { PublicationActions } from "@/features/manage-publication";
import { PausePosting } from "@/features/pause-posting";
import { formatDateTime } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Badge, Button, EmptyState, InlineAlert, PageHeader, Skeleton } from "@/shared/ui";

/** The publication queue and history as one table. */
export function QueuePage() {
  const { t } = useTranslation();
  const publications = usePublications();
  const rows = publications.data ?? [];
  const columns = ["clip", "account", "status", "created", "result", "actions"] as const;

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
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="w-full text-left text-body">
            <thead className="border-b border-border text-meta text-text-tertiary">
              <tr>
                {columns.map((column) => (
                  <th key={column} scope="col" className="px-4 py-3 font-medium">{t(`queue.columns.${column}`)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-b border-border last:border-0">
                  <td className="max-w-xs px-4 py-3">
                    <Link to="/clips/$clipId" params={{ clipId: row.clip_id }} className="line-clamp-1 font-medium hover:text-accent-strong">
                      {row.caption.split("\n")[0] || row.clip_id}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-text-secondary">@{row.account}</td>
                  <td className="px-4 py-3">
                    <Badge tone={publicationStatusTone(row.status)}>{t(`queue.status.${row.status}`, { defaultValue: row.status })}</Badge>
                  </td>
                  <td className="px-4 py-3 text-text-secondary">{formatDateTime(row.created_at)}</td>
                  <td className="px-4 py-3 text-meta text-text-tertiary">{row.error ?? row.remote_ref ?? "—"}</td>
                  <td className="px-4 py-3">
                    <PublicationActions publication={row} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
