import { type HealthCheckResult, healthTone } from "@/entities/health";
import { useTranslation } from "@/shared/i18n";
import { Badge } from "@/shared/ui";

/** One check: what it looked at, what it found and, when it failed, how to fix it. */
export function CheckRow({ check }: { check: HealthCheckResult }) {
  const { t } = useTranslation();
  return (
    <li className="flex flex-col gap-1 border-b border-border py-3 last:border-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-medium">{check.title}</span>
        <Badge tone={healthTone(check.state)}>{t(`health.state.${check.state}`)}</Badge>
      </div>
      <p className="text-body text-text-secondary">{check.detail}</p>
      {check.fix_hint ? (
        <p className="rounded-md bg-surface-muted px-3 py-2 text-meta text-text-secondary">
          <span className="font-medium text-text">{t("health.howToFix")} </span>
          {check.fix_hint}
        </p>
      ) : null}
    </li>
  );
}
