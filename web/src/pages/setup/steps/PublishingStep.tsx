import { useApplySettings, useSettings } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { InlineAlert, SegmentedControl, Skeleton } from "@/shared/ui";

const MODES = ["dry_run", "browser", "official"] as const;

/** Dry run is the safe default; the two posting modes are experimental and say so. */
export function PublishingStep() {
  const { t } = useTranslation();
  const settings = useSettings();
  const apply = useApplySettings();
  if (!settings.data) return <Skeleton className="h-40" />;
  const mode = String(settings.data.values.publishing?.mode ?? "dry_run");
  return (
    <div className="flex flex-col gap-4">
      <p className="text-body text-text-secondary">{t("setup.publishing.intro")}</p>
      <SegmentedControl
        label={t("setup.publishing.mode")}
        value={mode}
        onChange={(value) => apply.mutate({ publishing: { mode: value } })}
        segments={MODES.map((value) => ({ value, label: t(`setup.publishing.modes.${value}`) }))}
      />
      <p className="text-body text-text-secondary">{t(`setup.publishing.explain.${mode}`, { defaultValue: "" })}</p>
      {mode !== "dry_run" ? <InlineAlert tone="warning">{t("setup.publishing.experimental")}</InlineAlert> : null}
      {apply.isError ? <InlineAlert>{apply.error.message}</InlineAlert> : null}
    </div>
  );
}
