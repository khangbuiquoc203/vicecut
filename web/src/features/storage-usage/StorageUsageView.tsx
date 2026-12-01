import type { Storage } from "@/entities/storage";
import { useTranslation } from "@/shared/i18n";
import { formatBytes } from "@/shared/lib";
import { Button, InlineAlert, ProgressBar } from "@/shared/ui";

interface StorageUsageViewProps {
  storage: Storage;
  busy: boolean;
  cleaned: string;
  error: string;
  onClean: () => void;
}

/** How full the data folder is, what fills it, and a cleanup on request. */
export function StorageUsageView({ storage, busy, cleaned, error, onClean }: StorageUsageViewProps) {
  const { t } = useTranslation();
  const limited = storage.limit_bytes > 0;
  const used = formatBytes(storage.used_bytes);
  return (
    <section aria-label={t("storage.title")} className="flex flex-col gap-3 rounded-md bg-surface-muted p-4">
      <p className="text-body font-medium">
        {limited ? t("storage.usedOf", { used, limit: formatBytes(storage.limit_bytes) }) : t("storage.usedNoLimit", { used })}
      </p>
      {limited ? <ProgressBar value={Math.min(storage.used_bytes / storage.limit_bytes, 1)} label={t("storage.title")} /> : null}
      <ul className="grid grid-cols-2 gap-2 text-meta text-text-secondary sm:grid-cols-4">
        {storage.parts.map((part) => (
          <li key={part.name}>
            <span className="block">{t(`storage.parts.${part.name}`, { defaultValue: part.name })}</span>
            <span className="font-medium tabular-nums text-text">{formatBytes(part.bytes)}</span>
          </li>
        ))}
      </ul>
      {storage.over_limit ? <InlineAlert tone="warning">{t("storage.full")}</InlineAlert> : null}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-meta text-text-tertiary">{t("storage.freeable", { size: formatBytes(storage.freeable_bytes) })}</p>
        <Button size="sm" loading={busy} onClick={onClean}>
          {t("storage.clean")}
        </Button>
      </div>
      {cleaned ? <InlineAlert tone="success">{cleaned}</InlineAlert> : null}
      {error ? <InlineAlert>{error}</InlineAlert> : null}
    </section>
  );
}
