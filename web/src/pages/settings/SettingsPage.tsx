import { useSettings, useSettingsPresets, useSettingsSchema } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert, Skeleton } from "@/shared/ui";

import type { SettingsSection } from "./sections";
import { SettingsEditor } from "./SettingsEditor";
import { SettingsNav } from "./SettingsNav";

/** Settings stored in the database, edited per section, applied as soon as possible. */
export function SettingsPage({ section }: { section: SettingsSection }) {
  const { t } = useTranslation();
  const settings = useSettings();
  const schema = useSettingsSchema();
  const presets = useSettingsPresets();
  const failed = settings.error ?? schema.error ?? presets.error;
  return (
    <div className="grid gap-6 lg:grid-cols-[200px_minmax(0,1fr)] lg:gap-10">
      <SettingsNav />
      <div className="min-w-0">
        {failed ? (
          <InlineAlert action={<Button onClick={() => void settings.refetch()}>{t("common.retry")}</Button>}>
            {t("common.loadError", { detail: failed.message })}
          </InlineAlert>
        ) : null}
        {settings.data && schema.data && presets.data ? (
          <SettingsEditor section={section} saved={settings.data} schema={schema.data} presets={presets.data} />
        ) : failed ? null : (
          <div className="flex flex-col gap-4">
            <Skeleton className="h-12 w-64" />
            <Skeleton className="h-96" />
          </div>
        )}
      </div>
    </div>
  );
}
