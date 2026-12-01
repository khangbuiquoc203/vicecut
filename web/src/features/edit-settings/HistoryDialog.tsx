import { useState } from "react";

import { useSettingsHistory } from "@/entities/settings";
import { api, call } from "@/shared/api";
import { formatDateTime } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert, Skeleton } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";
import { useVersionedAction } from "./useVersionedAction";

/** The last 50 saves; restoring one creates a new version (it never rewrites history). */
export function HistoryDialog({ form }: { form: SettingsDraft }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const history = useSettingsHistory(open);
  const restore = useVersionedAction(
    (id: number, ifMatch: string) =>
      call(api.POST("/api/v1/settings/history/{entry_id}:revert", { params: { path: { entry_id: id } }, headers: { "If-Match": ifMatch } })),
    form.saved.version,
  );
  return (
    <>
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)}>
        {t("settings.history.button")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={t("settings.history.title")} description={t("settings.history.description")}>
        {history.isPending ? <Skeleton className="h-32" /> : null}
        {restore.isError ? <InlineAlert>{restore.error.message}</InlineAlert> : null}
        <ol className="flex max-h-96 flex-col overflow-y-auto">
          {(history.data ?? []).map((entry) => (
            <li key={entry.id} className="flex items-start justify-between gap-3 border-b border-border py-3 last:border-0">
              <div className="min-w-0">
                <p className="font-medium">{t("settings.history.version", { version: entry.version, date: formatDateTime(entry.created_at) })}</p>
                <p className="truncate text-meta text-text-tertiary">{entry.changed_paths.join(", ")}</p>
              </div>
              {entry.version === form.saved.version ? (
                <span className="text-meta text-text-tertiary">{t("settings.history.current")}</span>
              ) : (
                <Button size="sm" disabled={form.dirtyCount > 0} loading={restore.isPending && restore.variables === entry.id} onClick={() => restore.mutate(entry.id)}>
                  {t("settings.history.restore")}
                </Button>
              )}
            </li>
          ))}
        </ol>
      </Dialog>
    </>
  );
}
