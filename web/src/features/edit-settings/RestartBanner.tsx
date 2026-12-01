import { useMutation, useQueryClient } from "@tanstack/react-query";

import { systemKeys } from "@/entities/system";
import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";

export function RestartBanner({ form }: { form: SettingsDraft }) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const restart = useMutation({
    mutationFn: () => call(api.POST("/api/v1/engine:restart")),
    onSuccess: (engine) => {
      client.setQueryData(systemKeys.engine, engine);
      form.clearRestart();
    },
  });
  if (form.restartPending === 0) return null;
  return (
    <InlineAlert
      tone="warning"
      action={
        <Button variant="secondary" loading={restart.isPending} onClick={() => restart.mutate()}>
          {t("settings.restart.button")}
        </Button>
      }
    >
      {restart.isError ? restart.error.message : t("settings.restart.message", { count: form.restartPending })}
    </InlineAlert>
  );
}
