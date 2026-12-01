import { presetOf, type Preset } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { SegmentedControl } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";

/** Cautious / Balanced / Aggressive; editing any of their knobs shows Custom. */
export function PresetPicker({ form, presets }: { form: SettingsDraft; presets: readonly Preset[] }) {
  const { t } = useTranslation();
  const current = presetOf(form.saved.values, form.draft, presets);
  const segments = [
    ...presets.map((p) => ({ value: p.name, label: t(`settings.presets.${p.name}`, { defaultValue: p.name }) })),
    { value: "custom", label: t("settings.presets.custom"), disabled: true },
  ];
  return (
    <div className="flex flex-col items-start gap-2">
      <SegmentedControl
        label={t("settings.presets.label")}
        value={current}
        segments={segments}
        onChange={(name) => {
          const preset = presets.find((p) => p.name === name);
          if (preset) form.applyPreset(preset);
        }}
      />
      <p className="text-meta text-text-tertiary">{t(`settings.presets.help.${current}`)}</p>
    </div>
  );
}
