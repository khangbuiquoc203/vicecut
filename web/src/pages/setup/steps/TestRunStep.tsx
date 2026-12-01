import { ClipCard, useClips } from "@/entities/clip";
import { useJobs } from "@/entities/job";
import { ScanVodDialog } from "@/features/scan-vod";
import { useTranslation } from "@/shared/i18n";
import { formatPercent } from "@/shared/lib";
import { InlineAlert, ProgressBar } from "@/shared/ui";

/** Scan one finished live stream and look at the first clip: the proof that everything works. */
export function TestRunStep() {
  const { t } = useTranslation();
  const jobs = useJobs();
  const clips = useClips([]);
  const scan = (jobs.data ?? []).find((job) => job.kind === "scan_vod");
  const first = clips.data?.pages.flatMap((page) => page.items)[0];
  return (
    <div className="flex flex-col gap-4">
      <p className="text-body text-text-secondary">{t("setup.test.intro")}</p>
      <div>
        <ScanVodDialog />
      </div>
      {scan ? (
        <div className="rounded-md border border-border p-4">
          <p className="font-medium">{t(`jobs.status.${scan.status}`)}</p>
          <ProgressBar value={scan.progress} label={t("jobs.columns.progress")} />
          <p className="mt-1 text-meta text-text-tertiary">
            {formatPercent(scan.progress)} {scan.step ? `· ${scan.step}` : ""}
          </p>
          {scan.error ? <InlineAlert>{scan.error}</InlineAlert> : null}
        </div>
      ) : null}
      {first ? (
        <div className="max-w-xs">
          <p className="mb-2 text-meta font-medium text-text-tertiary">{t("setup.test.firstClip")}</p>
          <ClipCard clip={first} />
        </div>
      ) : null}
    </div>
  );
}
