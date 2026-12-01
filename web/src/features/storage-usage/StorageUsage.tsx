import { useMutation, useQueryClient } from "@tanstack/react-query";

import { storageKeys, useStorage } from "@/entities/storage";
import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { formatBytes } from "@/shared/lib";

import { StorageUsageView } from "./StorageUsageView";

/** Settings > Storage: the data folder against the limit, with "Clean up now". */
export function StorageUsage() {
  const { t } = useTranslation();
  const client = useQueryClient();
  const storage = useStorage();
  const clean = useMutation({
    mutationFn: () => call(api.POST("/api/v1/storage:clean")),
    onSuccess: () => client.invalidateQueries({ queryKey: storageKeys.all }),
  });
  if (!storage.data) return null;
  const report = clean.data;
  return (
    <StorageUsageView
      storage={storage.data}
      busy={clean.isPending}
      cleaned={report ? t("storage.cleaned", { count: report.deleted, size: formatBytes(report.freed_bytes) }) : ""}
      error={clean.isError ? clean.error.message : ""}
      onClean={() => clean.mutate()}
    />
  );
}
