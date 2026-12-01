import { ExternalLink } from "lucide-react";

import { ChannelStatusBadge, channelUrl, useChannels, WATCHED_STATUSES } from "@/entities/channel";
import { AddChannelDialog } from "@/features/add-channel";
import { ChannelActions, PrioritySelect } from "@/features/manage-channel";
import { useTranslation } from "@/shared/i18n";
import { Button, EmptyState, InlineAlert, PageHeader, Skeleton } from "@/shared/ui";

const COLUMNS = ["streamer", "status", "priority", "clips", "score", "actions"] as const;

/** The followed streamers, with quick actions. */
export function ChannelsPage() {
  const { t } = useTranslation();
  const channels = useChannels(WATCHED_STATUSES);
  const rows = channels.data ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("channels.title")} subtitle={t("channels.subtitle")} actions={<AddChannelDialog />} />
      {channels.isError ? (
        <InlineAlert action={<Button onClick={() => void channels.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: channels.error.message })}
        </InlineAlert>
      ) : null}
      {channels.isPending ? <Skeleton className="h-48" /> : null}
      {!channels.isPending && rows.length === 0 && !channels.isError ? <EmptyState message={t("channels.empty")} /> : null}
      {rows.length > 0 ? (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="w-full text-left text-body">
            <thead className="border-b border-border text-meta text-text-tertiary">
              <tr>
                {COLUMNS.map((column) => (
                  <th key={column} scope="col" className={`px-4 py-3 font-medium ${column === "actions" ? "text-right" : ""}`}>
                    {t(`channels.columns.${column}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-3">
                    <div className="whitespace-nowrap font-medium">{row.name}</div>
                    <a
                      href={channelUrl(row)}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-center gap-1 text-meta text-text-tertiary hover:text-accent-strong"
                    >
                      {row.handle} <ExternalLink aria-hidden size={12} />
                    </a>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <ChannelStatusBadge status={row.status} />
                  </td>
                  <td className="px-4 py-3">
                    <PrioritySelect channel={row} />
                  </td>
                  <td className="px-4 py-3 tabular-nums text-text-secondary">{row.clips_7d}</td>
                  <td className="px-4 py-3 tabular-nums text-text-secondary">{row.avg_score ?? "—"}</td>
                  <td className="px-4 py-3">
                    <ChannelActions channel={row} />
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
