import { useState } from "react";

import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";
import { useVersionedAction } from "./useVersionedAction";

export function ResetSectionButton({ section, form }: { section: string; form: SettingsDraft }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const reset = useVersionedAction(
    (name: string, ifMatch: string) =>
      call(api.POST("/api/v1/settings/{section}:reset", { params: { path: { section: name } }, headers: { "If-Match": ifMatch } })),
    form.saved.version,
  );
  const title = t("settings.reset.title", { section: t(`settings.sections.${section}`) });
  return (
    <>
      <Button variant="ghost" size="sm" disabled={form.dirtyCount > 0} onClick={() => setOpen(true)}>
        {t("settings.reset.button")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={title} description={t("settings.reset.description")}>
        {reset.isError ? <InlineAlert>{reset.error.message}</InlineAlert> : null}
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setOpen(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant="danger" loading={reset.isPending} onClick={() => reset.mutate(section, { onSuccess: () => setOpen(false) })}>
            {t("settings.reset.confirm")}
          </Button>
        </div>
      </Dialog>
    </>
  );
}
