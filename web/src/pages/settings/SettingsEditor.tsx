import type { TFunction } from "i18next";
import type { ReactNode } from "react";

import { type Preset, type Settings, type SettingsSchema, toPatch } from "@/entities/settings";
import {
  ConflictDialog,
  HistoryDialog,
  LeaveGuard,
  PresetPicker,
  ResetSectionButton,
  RestartBanner,
  SaveBar,
  SectionForm,
  useSettingsDraft,
} from "@/features/edit-settings";
import { SecretList } from "@/features/manage-secrets";
import { AiTestButton, CaptionPreview, type DraftPatch, PreviewFrame, TestMessageButton } from "@/features/settings-tools";
import { StorageUsage } from "@/features/storage-usage";
import { useTranslation } from "@/shared/i18n";
import { InlineAlert, PageHeader } from "@/shared/ui";

import type { SettingsSection } from "./sections";
import { SystemSection } from "./SystemSection";

export interface SettingsEditorProps {
  section: SettingsSection;
  saved: Settings;
  schema: SettingsSchema;
  presets: readonly Preset[];
}

/** Tools and secrets that belong to a group of fields, per section. */
function slotsFor(section: SettingsSection, draft: DraftPatch, t: TFunction): Record<string, ReactNode> {
  switch (section) {
    case "ai":
      return { model: <><SecretList names={["llm_api_key"]} /><AiTestButton draft={draft} /></> };
    case "render":
      return { main: <PreviewFrame draft={draft} /> };
    case "publishing":
      return { main: <><CaptionPreview draft={draft} /><SecretList names={["tiktok_client_key", "tiktok_client_secret"]} /></> };
    case "live":
      return {
        main: (
          <>
            <InlineAlert tone="warning">{t("settings.secrets.cookiesWarning")}</InlineAlert>
            <SecretList names={["youtube_cookies_file", "youtube_cookies_browser"]} />
          </>
        ),
      };
    case "storage":
      return { main: <StorageUsage /> };
    case "notifications":
      return { main: <><SecretList names={["telegram_bot_token"]} /><TestMessageButton draft={draft} /></> };
    default:
      return {};
  }
}

export function SettingsEditor({ section, saved, schema, presets }: SettingsEditorProps) {
  const { t } = useTranslation();
  const form = useSettingsDraft(saved, schema.fields);
  const fields = schema.fields.filter((f) => f.section === section);
  const actions = (
    <>
      {section !== "system" ? <ResetSectionButton section={section} form={form} /> : null}
      <HistoryDialog form={form} />
    </>
  );
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t(`settings.sections.${section}`)} subtitle={t(`settings.subtitles.${section}`)} actions={actions} />
      {saved.ignored_config_paths.length > 0 ? (
        <InlineAlert tone="info">{t("settings.ignoredConfig", { count: saved.ignored_config_paths.length })}</InlineAlert>
      ) : null}
      <RestartBanner form={form} />
      {section === "detection" ? <PresetPicker form={form} presets={presets} /> : null}
      {section === "system" ? (
        <SystemSection />
      ) : (
        <SectionForm section={section} fields={fields} form={form} slots={slotsFor(section, toPatch(form.draft), t)} />
      )}
      <SaveBar form={form} />
      <ConflictDialog form={form} />
      <LeaveGuard form={form} />
    </div>
  );
}
