import { useQueryClient } from "@tanstack/react-query";

import { useTrackedJob } from "@/entities/job";
import { useApplySettings } from "@/entities/settings";
import { type Recommendation, setupKeys } from "@/entities/setup";
import { api, call } from "@/shared/api";

/** What the model step can do: apply the recommendation, go without AI, download models. */
export function useModelChoices(recommended: Recommendation) {
  const client = useQueryClient();
  const apply = useApplySettings();
  const refresh = () => void client.invalidateQueries({ queryKey: setupKeys.recommendation });
  const llmName = recommended.llm_model ?? "";
  const pull = useTrackedJob(
    () => call(api.POST("/api/v1/models/ollama:pull", { body: { model: llmName } })),
    refresh,
  );
  const whisper = useTrackedJob(
    () => call(api.POST("/api/v1/models/whisper:download", { body: { model: recommended.whisper.model } })),
  );

  const applyRecommended = () =>
    apply.mutate({
      ai: {
        whisper_model: recommended.whisper.model,
        whisper_device: recommended.whisper.device,
        whisper_compute_type: recommended.whisper.compute_type,
        judge_provider: recommended.judge_provider,
        ...(llmName ? { llm_model: llmName } : {}),
      },
      ...(recommended.max_sessions ? { live: { max_sessions: recommended.max_sessions } } : {}),
    });
  const withoutAi = () => apply.mutate({ ai: { judge_provider: "heuristic" } });

  return { apply, pull, whisper, applyRecommended, withoutAi };
}
