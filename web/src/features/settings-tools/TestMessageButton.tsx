import { useMutation } from "@tanstack/react-query";

import { api, callEmpty } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

import type { DraftPatch } from "./types";

export function TestMessageButton({ draft }: { draft: DraftPatch }) {
  const { t } = useTranslation();
  const send = useMutation({
    mutationFn: () => callEmpty(api.POST("/api/v1/settings/notifications:test", { body: { draft } })),
  });
  return (
    <div className="flex flex-col items-start gap-3">
      <Button onClick={() => send.mutate()} loading={send.isPending}>
        {t("settings.tools.sendTest")}
      </Button>
      {send.isSuccess ? <InlineAlert tone="success">{t("settings.tools.sent")}</InlineAlert> : null}
      {send.isError ? <InlineAlert>{send.error.message}</InlineAlert> : null}
    </div>
  );
}
