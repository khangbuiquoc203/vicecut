import { useEffect, useRef, useState } from "react";

import { useJobLog } from "@/entities/job";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

const TIME = new Intl.DateTimeFormat("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });

function timeOf(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : TIME.format(date);
}

/** The job's own log: newest line at the bottom, follows new lines unless switched off, can be copied. */
export function JobLog({ jobId }: { jobId: string }) {
  const { t } = useTranslation();
  const log = useJobLog(jobId);
  const lines = log.data ?? [];
  const [follow, setFollow] = useState(true);
  const [copied, setCopied] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (follow && box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [follow, lines.length]);

  const copy = async () => {
    const text = lines.map((line) => `${timeOf(line.at)} ${line.message}`).join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false); // clipboard blocked: nothing to do
    }
  };

  return (
    <section aria-label={t("jobs.log.title")} className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-body font-medium">{t("jobs.log.title")}</h3>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-meta text-text-secondary">
            <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
            {t("jobs.log.follow")}
          </label>
          <Button variant="ghost" onClick={() => void copy()} disabled={lines.length === 0}>
            {copied ? t("jobs.log.copied") : t("jobs.log.copy")}
          </Button>
        </div>
      </div>
      <div
        ref={box}
        tabIndex={0}
        role="log"
        aria-label={t("jobs.log.title")}
        className="max-h-56 overflow-y-auto rounded-md border border-border bg-surface-muted p-3 font-mono text-meta"
      >
        {lines.length === 0 ? (
          <p className="text-text-tertiary">{t("jobs.log.empty")}</p>
        ) : (
          <ul className="flex flex-col gap-1">
            {lines.map((line, index) => (
              <li key={`${line.at}-${index}`} className="flex gap-3">
                <time dateTime={line.at} className="shrink-0 tabular-nums text-text-tertiary">
                  {timeOf(line.at)}
                </time>
                <span className="min-w-0 break-words">{line.message}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
