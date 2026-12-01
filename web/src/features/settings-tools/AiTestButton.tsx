import { useMutation } from "@tanstack/react-query";

import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import type { DraftPatch } from "./types";

/** Calls the model with a tiny prompt using the values on screen (saved or not). */
export function AiTestButton({ draft }: { draft: DraftPatch }) {
  const { t } = useTranslation();
  const test = useMutation({ mutationFn: () => call(api.POST("/api/v1/settings/ai:test", { body: { draft } })) });
  const result = test.data;
  return (
    <div className="flex flex-col items-start gap-3">
      <Button onClick={() => test.mutate()} loading={test.isPending}>
        {t("settings.tools.testAi")}
      </Button>
      {result ? (
        <InlineAlert tone={result.model_installed === false ? "warning" : "success"}>
          {result.model_installed === false
            ? t("settings.tools.aiNotPulled", { model: result.model, models: result.installed_models.join(", ") || "—" })
            : t("settings.tools.aiOk", { model: result.model, ms: result.latency_ms, reply: result.reply })}
        </InlineAlert>
      ) : null}
      {test.isError ? <InlineAlert>{t("settings.tools.aiFailed", { detail: test.error.message })}</InlineAlert> : null}
    </div>
  );
}
