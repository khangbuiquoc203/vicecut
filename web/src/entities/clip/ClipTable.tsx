import { Link } from "@tanstack/react-router";

import { formatDateTime, formatDuration } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { DataTable, type Column } from "@/shared/ui";

import type { Clip } from "./api";
import { ClipStatusBadge } from "./ClipStatusBadge";
import type { ClipTab } from "./status";

type Key = "hook" | "channel" | "score" | "length" | "created" | "status";

/** The library as rows, for scanning many clips at once: hook, channel, score, length, date. */
export function ClipTable({ clips, tab }: { clips: readonly Clip[]; tab: ClipTab }) {
  const { t } = useTranslation();
  const columns: Column<Key>[] = [
    { key: "hook", header: t("clips.columns.hook") },
    { key: "channel", header: t("clips.columns.channel") },
    { key: "score", header: t("clips.columns.score"), align: "end" },
    { key: "length", header: t("clips.columns.length"), align: "end" },
    { key: "created", header: t("clips.columns.created") },
    { key: "status", header: t("clips.columns.status") },
  ];
  const rows = clips.map((clip) => ({
    key: clip.id,
    cells: {
      hook: (
        <Link to="/clips/$clipId" params={{ clipId: clip.id }} search={tab === "pending" ? {} : { tab }} className="line-clamp-2 font-medium hover:text-accent-strong">
          {clip.hook || "—"}
        </Link>
      ),
      channel: <span className="text-text-secondary">{clip.channel_name || "—"}</span>,
      score: <span className="tabular-nums">{clip.viral_score}/10</span>,
      length: <span className="tabular-nums">{formatDuration(clip.duration_s)}</span>,
      created: <span className="whitespace-nowrap text-text-secondary">{clip.created_at ? formatDateTime(clip.created_at) : "—"}</span>,
      status: <ClipStatusBadge status={clip.status} />,
    },
  }));
  return <DataTable label={t("clips.title")} columns={columns} rows={rows} />;
}
