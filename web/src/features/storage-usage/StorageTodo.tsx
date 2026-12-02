import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";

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
    <li>
      <Link
        to="/settings/$section"
        params={{ section: "storage" }}
        className="group -mx-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 rounded-md px-3 py-3 hover:bg-surface-muted"
      >
        <span className={storage.over_limit ? "text-danger" : "text-warning"}>
          {storage.over_limit ? t("dashboard.todoStorageFull") : t("dashboard.todoStorageNearly", { percent: formatPercent(share) })}
        </span>
        <span className="inline-flex items-center gap-1 font-medium text-accent-strong">
          {t("dashboard.openStorage")}
          <ChevronRight aria-hidden size={16} className="transition-transform duration-fast group-hover:translate-x-0.5" />
        </span>
      </Link>
    </li>
  );
}
