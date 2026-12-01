import { useState } from "react";

import { currentValue, savedValue } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";

/** Sticky at the bottom while there are unsaved changes; Ctrl/Cmd+S saves (see LeaveGuard). */
export function SaveBar({ form }: { form: SettingsDraft }) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  if (form.dirtyCount === 0) return null;
  const save = () => (form.restartPaths.length > 0 ? setConfirming(true) : form.save());
  return (
    <div className="sticky bottom-0 z-10 -mx-4 mt-6 border-t border-border bg-surface px-4 py-3 shadow-float max-md:bottom-16 md:-mx-8 md:px-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-body font-medium">{t("settings.unsaved", { count: form.dirtyCount })}</span>
        <div className="flex gap-2">
          <Button variant="ghost" onClick={form.discard} disabled={form.saving}>
            {t("settings.discard")}
          </Button>
          <Button variant="primary" onClick={save} loading={form.saving} aria-keyshortcuts="Control+S Meta+S">
            {t("common.save")}
          </Button>
        </div>
      </div>
      {form.saveError ? <InlineAlert>{form.saveError}</InlineAlert> : null}
      {Object.keys(form.fieldErrors).length > 0 ? <InlineAlert>{t("settings.fixErrors")}</InlineAlert> : null}
      <Dialog open={confirming} onOpenChange={setConfirming} title={t("settings.restartConfirm.title")} description={t("settings.restartConfirm.description")}>
        <ul className="mb-6 flex flex-col gap-1 text-body">
          {form.restartPaths.map((path) => (
            <li key={path}>
              <span className="font-medium">{t(`settings.fields.${path}.label`, { defaultValue: path })}</span>:{" "}
              {JSON.stringify(savedValue(form.saved.values, path))} → {JSON.stringify(currentValue(form.saved.values, form.draft, path))}
            </li>
          ))}
        </ul>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirming(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant="primary" onClick={() => { setConfirming(false); form.save(); }}>
            {t("settings.restartConfirm.save")}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
