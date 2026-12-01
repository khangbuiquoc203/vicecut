import { useQuery } from "@tanstack/react-query";

import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { InlineAlert } from "@/shared/ui";

import type { DraftPatch } from "./types";
import { useDebounced } from "./useDebounced";

/** The final TikTok caption, built by the server's caption code (never re-implemented here). */
export function CaptionPreview({ draft }: { draft: DraftPatch }) {
  const { t } = useTranslation();
  const debounced = useDebounced(draft, 400);
  const preview = useQuery({
    queryKey: ["settings", "caption-preview", debounced],
    queryFn: () => call(api.POST("/api/v1/settings/publishing:preview-caption", { body: { draft: debounced } })),
    placeholderData: (previous) => previous,
  });
  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-meta font-medium text-text-secondary">{t("settings.tools.captionPreview")}</h3>
      {preview.isError ? (
        <InlineAlert tone="warning">{preview.error.message}</InlineAlert>
      ) : (
        <pre aria-live="polite" className="whitespace-pre-wrap rounded-md border border-border bg-surface-muted p-3 font-sans text-body">
          {preview.data?.caption ?? "…"}
        </pre>
      )}
    </div>
  );
}
