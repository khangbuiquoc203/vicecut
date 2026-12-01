import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import type { DraftPatch } from "./types";

async function fetchPreview(draft: DraftPatch): Promise<Blob> {
  const response = await fetch("/api/v1/settings/render:preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ draft }),
  });
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.blob();
}

/** One frame rendered by ffmpeg/libass with the style on screen (font, sizes, colours). */
export function PreviewFrame({ draft }: { draft: DraftPatch }) {
  const { t } = useTranslation();
  const [url, setUrl] = useState("");
  const preview = useMutation({
    mutationFn: () => fetchPreview(draft),
    onSuccess: (blob) => setUrl(URL.createObjectURL(blob)),
  });
  useEffect(() => () => (url ? URL.revokeObjectURL(url) : undefined), [url]);
  return (
    <div className="flex flex-col items-start gap-3">
      <Button onClick={() => preview.mutate()} loading={preview.isPending}>
        {t("settings.tools.previewFrame")}
      </Button>
      {preview.isError ? <InlineAlert>{t("settings.tools.previewFailed", { detail: preview.error.message })}</InlineAlert> : null}
      {url ? <img src={url} alt={t("settings.tools.previewAlt")} className="w-full max-w-[270px] rounded-md border border-border" /> : null}
    </div>
  );
}
