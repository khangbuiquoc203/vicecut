import { Link } from "@tanstack/react-router";

import { storageNeedsAttention, storageShare, useStorage } from "@/entities/storage";
import { useTranslation } from "@/shared/i18n";
import { formatPercent } from "@/shared/lib";

/** A dashboard to-do while the data folder is full (scans wait) or nearly so. */
export function StorageTodo() {
  const { t } = useTranslation();
  const storage = useStorage().data;
  if (!storage || !storageNeedsAttention(storage)) return null;
  const share = storageShare(storage) ?? 1;
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 py-3">
      <span className={storage.over_limit ? "text-danger" : "text-warning"}>
        {storage.over_limit ? t("dashboard.todoStorageFull") : t("dashboard.todoStorageNearly", { percent: formatPercent(share) })}
      </span>
      <Link to="/settings/$section" params={{ section: "storage" }} className="font-medium text-accent-strong hover:underline">
        {t("dashboard.openStorage")}
      </Link>
    </li>
  );
}
