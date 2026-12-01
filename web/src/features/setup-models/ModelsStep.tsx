import { type Recommendation, useRecommendation } from "@/entities/setup";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert, Skeleton } from "@/shared/ui";

import { ModelDownload } from "./ModelDownload";
import { useModelChoices } from "./useModelChoices";

/** Setup > AI models: what suits this machine, apply it, download what is missing, or go without AI. */
export function ModelsStep() {
  const { t } = useTranslation();
  const recommendation = useRecommendation();
  if (recommendation.isError) {
    return <InlineAlert>{t("common.loadError", { detail: recommendation.error.message })}</InlineAlert>;
  }
  if (!recommendation.data) return <Skeleton className="h-64" />;
  return <Choices recommended={recommendation.data} />;
}

function Choices({ recommended }: { recommended: Recommendation }) {
  const { t } = useTranslation();
  const { apply, pull, whisper, applyRecommended, withoutAi } = useModelChoices(recommended);
  const gpu = recommended.gpu_name ? `${recommended.gpu_name} (${recommended.gpu_vram_gb} GB)` : t("setup.models.noGpu");
  const llm = recommended.llm_model;
  return (
    <div className="flex flex-col gap-4">
      <p className="text-body text-text-secondary">
        {t("setup.models.machine", { cores: recommended.cpu_cores, ram: recommended.ram_gb, gpu })}
      </p>
      {llm === null ? <InlineAlert tone="warning">{t("setup.models.noOllama")}</InlineAlert> : null}
      <ModelDownload
        title={t("setup.models.whisperTitle")}
        name={recommended.whisper.model}
        hint={t("setup.models.whisperHint", { device: recommended.whisper.device })}
        alreadyThere={false}
        job={whisper}
      />
      {llm ? (
        <ModelDownload
          title={t("setup.models.llmTitle")}
          name={llm}
          hint={t("setup.models.llmHint")}
          alreadyThere={recommended.installed_models.some((m) => m === llm || m === `${llm}:latest`)}
          job={pull}
        />
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" loading={apply.isPending} onClick={applyRecommended}>
          {t("setup.models.apply")}
        </Button>
        <Button onClick={withoutAi} loading={apply.isPending}>
          {t("setup.models.withoutAi")}
        </Button>
      </div>
      {apply.isSuccess ? <InlineAlert tone="success">{t("setup.models.applied")}</InlineAlert> : null}
      {apply.isError ? <InlineAlert>{apply.error.message}</InlineAlert> : null}
    </div>
  );
}
