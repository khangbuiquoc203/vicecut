import { type HealthReport } from "@/entities/health";
import { useTranslation } from "@/shared/i18n";
import { formatDateTime, formatPercent } from "@/shared/lib";
import { Button, InlineAlert, ProgressBar, Skeleton } from "@/shared/ui";

import { CheckRow } from "./CheckRow";

export interface HealthPanelProps {
  report: HealthReport | undefined;
  running: boolean;
  progress: number;
  step: string;
  error: string;
  onRun: () => void;
}

/** The checks, their verdicts and fixes, and a "Check again" button. Purely presentational. */
export function HealthPanel({ report, running, progress, step, error, onRun }: HealthPanelProps) {
  const { t } = useTranslation();
  const results = report?.results ?? [];
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-meta text-text-tertiary">
          {report?.checked_at ? t("health.checkedAt", { date: formatDateTime(report.checked_at) }) : t("health.notChecked")}
        </p>
        <Button size="sm" loading={running} onClick={onRun}>
          {t("health.checkAgain")}
        </Button>
      </div>
      {running ? (
        <div>
          <ProgressBar value={progress} label={t("health.running")} />
          <p className="mt-1 text-meta text-text-tertiary">
            {formatPercent(progress)} {step ? `· ${step}` : ""}
          </p>
        </div>
      ) : null}
      {error ? <InlineAlert>{error}</InlineAlert> : null}
      {report?.overall === "blocker" ? <InlineAlert>{t("health.blocked")}</InlineAlert> : null}
      {report === undefined ? <Skeleton className="h-40" /> : null}
      <ul>
        {results.map((check) => (
          <CheckRow key={check.id} check={check} />
        ))}
      </ul>
    </div>
  );
}
