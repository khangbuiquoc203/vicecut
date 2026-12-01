import { Check, Circle, CircleDot, SkipForward, X, type LucideIcon } from "lucide-react";

import { useTranslation } from "@/shared/i18n";
import { formatNumber, formatPercent } from "@/shared/lib";
import { ProgressBar } from "@/shared/ui";

import { describeMetrics, type JobDetail, type MetricPart, type Stage } from "../progress";

const ICONS: Record<Stage["status"], { icon: LucideIcon; color: string }> = {
  done: { icon: Check, color: "text-success" },
  running: { icon: CircleDot, color: "text-info" },
  pending: { icon: Circle, color: "text-text-tertiary" },
  skipped: { icon: SkipForward, color: "text-text-tertiary" },
  failed: { icon: X, color: "text-danger" },
};

/** The job's stages as a vertical stepper; the running one shows its sentence, bar and figures. */
export function StageStepper({ detail }: { detail: JobDetail }) {
  const { t } = useTranslation();
  return (
    <ol aria-label={t("jobs.progress.stages")} className="flex flex-col">
      {detail.stages.map((stage, index) => {
        const current = stage.key === detail.current_stage;
        const idle = stage.status === "running" && !current;
        const { icon: Icon, color } = ICONS[stage.status];
        const last = index === detail.stages.length - 1;
        return (
          <li key={stage.key} aria-current={current ? "step" : undefined} className="flex gap-3">
            <div className="flex flex-col items-center">
              <span className={`mt-0.5 ${idle ? "text-text-tertiary" : color}`}>
                <Icon size={16} aria-hidden />
              </span>
              {last ? null : <span aria-hidden className="my-1 w-px flex-1 bg-border" />}
            </div>
            <div className="min-w-0 flex-1 pb-4">
              <p className={`text-body ${stage.status === "pending" || stage.status === "skipped" ? "text-text-tertiary" : "font-medium"}`}>
                {t(`jobs.stage.${stage.key}`, { defaultValue: stage.key })}
                <span className="sr-only"> — {t(`jobs.stageStatus.${stage.status}`)}</span>
              </p>
              <StageBody stage={stage} current={current} />
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function StageBody({ stage, current }: { stage: Stage; current: boolean }) {
  const { t } = useTranslation();
  if (stage.status === "failed") {
    return <p className="mt-1 text-meta text-danger">{stage.error}</p>;
  }
  if (stage.status === "skipped") {
    return <p className="mt-1 text-meta text-text-tertiary">{t("jobs.stageStatus.skipped")}</p>;
  }
  const total = stage.items_total;
  if (stage.status === "done") {
    return total ? <p className="mt-1 text-meta tabular-nums text-text-secondary">{t("jobs.progress.clipsDone", { done: stage.items_done, total })}</p> : null;
  }
  if (stage.status !== "running") return null;
  if (!current) {
    // Clip by clip the stages take turns: one that is not working right now only shows its count.
    return total ? <p className="mt-1 text-meta tabular-nums text-text-tertiary">{t("jobs.progress.clipsDone", { done: stage.items_done, total })}</p> : null;
  }
  const figures = [
    total ? t("jobs.progress.clipOf", { done: Math.min(stage.items_done + 1, total), total }) : null,
    ...describeMetrics(stage).map((part) => metricText(t, part)),
  ].filter((text): text is string => text !== null);
  return (
    <div className="mt-1 flex flex-col gap-1.5">
      {stage.detail ? <p className="text-meta text-text-secondary">{stage.detail}</p> : null}
      <div className="flex items-center gap-3">
        <ProgressBar value={stage.fraction} label={t(`jobs.stage.${stage.key}`, { defaultValue: stage.key })} />
        <span className="w-10 shrink-0 text-right text-meta tabular-nums text-text-tertiary">{formatPercent(stage.fraction)}</span>
      </div>
      {figures.length > 0 ? <p className="text-meta tabular-nums text-text-secondary">{figures.join(" · ")}</p> : null}
    </div>
  );
}

function metricText(t: (key: string, values?: Record<string, unknown>) => string, part: MetricPart): string {
  switch (part.kind) {
    case "bytes":
      return part.total === null
        ? t("jobs.metric.bytesOnly", { done: part.done })
        : t("jobs.metric.bytes", { done: part.done, total: part.total });
    case "speed":
      return part.perSecond;
    case "messages":
      return t("jobs.metric.messages", { count: formatNumber(part.count) });
    case "video":
      return part.total === null
        ? t("jobs.metric.videoOnly", { done: part.done })
        : t("jobs.metric.video", { done: part.done, total: part.total });
    case "realtime":
      return t("jobs.metric.realtime", { times: part.times });
  }
}
