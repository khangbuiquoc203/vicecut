import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { savedValue, settingsKeys } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";

/** 412 or a save in another tab: never overwrite silently. Reload (drop mine) or review the diff. */
export function ConflictDialog({ form }: { form: SettingsDraft }) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const [reviewing, setReviewing] = useState(false);
  const reload = () => {
    form.discard();
    setReviewing(false);
    void client.invalidateQueries({ queryKey: settingsKeys.current });
  };
  return (
    <Dialog open={form.conflict} onOpenChange={() => undefined} title={t("settings.conflict.title")} description={t("settings.conflict.description")}>
      {reviewing ? (
        <table className="mb-6 w-full text-left text-meta">
          <thead className="text-text-tertiary">
            <tr>
              <th scope="col" className="py-1">{t("settings.conflict.field")}</th>
              <th scope="col" className="py-1">{t("settings.conflict.mine")}</th>
              <th scope="col" className="py-1">{t("settings.conflict.server")}</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(form.draft).map(([path, mine]) => (
              <tr key={path} className="border-t border-border">
                <td className="py-1 pr-2">{t(`settings.fields.${path}.label`, { defaultValue: path })}</td>
                <td className="py-1 pr-2">{JSON.stringify(mine)}</td>
                <td className="py-1">{JSON.stringify(savedValue(form.saved.values, path))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      <div className="flex justify-end gap-2">
        {!reviewing ? <Button onClick={() => setReviewing(true)}>{t("settings.conflict.review")}</Button> : null}
        <Button variant="primary" onClick={reload}>
          {t("settings.conflict.reload")}
        </Button>
      </div>
    </Dialog>
  );
}
