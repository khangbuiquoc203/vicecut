import { useState, type FormEvent } from "react";

import { JobLink } from "@/entities/job";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert, TextField } from "@/shared/ui";

import { useScanVod } from "./useScanVod";

/** "Scan a video": the primary action of the clip pages. */
export function ScanVodDialog({ variant = "primary" }: { variant?: "primary" | "secondary" }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [url, setUrl] = useState("");
  const [maxClips, setMaxClips] = useState("");
  const scan = useScanVod();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    // The link is cleared once sent: pressing Start again cannot queue the same scan twice.
    scan.mutate({ url, maxClips: maxClips === "" ? null : Number(maxClips) }, { onSuccess: () => setUrl("") });
  };

  return (
    <>
      <Button
        variant={variant}
        onClick={() => {
          scan.reset(); // a new visit starts clean
          setOpen(true);
        }}
      >
        {t("scan.open")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={t("scan.title")} description={t("scan.description")}>
        <form className="flex flex-col gap-4" onSubmit={submit}>
          <TextField
            label={t("scan.url")}
            placeholder={t("scan.urlPlaceholder")}
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            type="url"
            required
          />
          <TextField
            label={t("scan.maxClips")}
            type="number"
            min={1}
            max={40}
            placeholder={t("scan.maxClipsAuto")}
            value={maxClips}
            onChange={(e) => setMaxClips(e.target.value)}
          />
          {scan.isSuccess ? (
            <InlineAlert tone={scan.data.existing ? "info" : "success"} action={<JobLink jobId={scan.data.job_id} />}>
              {scan.data.existing ? t("scan.already") : t("scan.queued")}
            </InlineAlert>
          ) : null}
          {scan.isError ? <InlineAlert>{t("common.loadError", { detail: scan.error.message })}</InlineAlert> : null}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setOpen(false)}>
              {t("common.close")}
            </Button>
            <Button variant="primary" type="submit" loading={scan.isPending}>
              {t("scan.submit")}
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
