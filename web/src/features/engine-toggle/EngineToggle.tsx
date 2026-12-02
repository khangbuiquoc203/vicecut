import { useMutation, useQueryClient } from "@tanstack/react-query";

import { systemKeys, useEngine } from "@/entities/system";
import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

const DOT: Record<string, string> = {
  running: "bg-success",
  starting: "bg-warning",
  stopping: "bg-warning",
  error: "bg-danger",
  stopped: "bg-text-tertiary",
};

/** Top-bar engine status + Start/Stop. */
export function EngineToggle() {
  const { t } = useTranslation();
  const client = useQueryClient();
  const engine = useEngine();
  const state = engine.data?.state ?? "stopped";
  const running = state === "running";
  const toggle = useMutation({
    mutationFn: () => call(running ? api.POST("/api/v1/engine:stop") : api.POST("/api/v1/engine:start")),
    onSuccess: (data) => {
      client.setQueryData(systemKeys.engine, data);
      void client.invalidateQueries({ queryKey: systemKeys.dashboard });
    },
  });
  return (
    <div className="flex items-center gap-3">
      <span className="flex items-center gap-2 text-meta font-medium text-text-secondary max-sm:sr-only" aria-live="polite">
        {/* unslop-anything-ignore status-dot: a real state (running, stopped, error), always next to its words */}
        <span aria-hidden className={`h-2 w-2 rounded-full ${DOT[state] ?? DOT.stopped}`} />
        {t("engine.label")}: {t(`engine.state.${state}`)}
      </span>
      <Button size="sm" variant="secondary" loading={toggle.isPending} onClick={() => toggle.mutate()}>
        {running ? t("engine.stop") : t("engine.start")}
      </Button>
    </div>
  );
}
