import type { FieldSpec } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";

import { ApplyBadge } from "./ApplyBadge";
import { FieldControl } from "./FieldControl";

export interface SettingFieldProps {
  spec: FieldSpec;
  value: unknown;
  changed: boolean;
  error?: string;
  onChange: (value: unknown) => void;
}

/** Label, plain-language help, apply-level badge, the control and its error. */
export function SettingField({ spec, value, changed, error, onChange }: SettingFieldProps) {
  const { t } = useTranslation();
  const id = `setting-${spec.path.replace(".", "-")}`;
  const help = t(`settings.fields.${spec.path}.help`, { defaultValue: "" });
  const describedBy = `${id}-help`;
  return (
    <div className="flex flex-col gap-2 border-b border-border py-4 last:border-0">
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor={id} className="font-medium text-text">
          {t(`settings.fields.${spec.path}.label`, { defaultValue: spec.name })}
        </label>
        {changed ? <span className="text-meta text-accent-strong">{t("settings.edited")}</span> : null}
        <span className="ml-auto">
          <ApplyBadge level={spec.apply_level} />
        </span>
      </div>
      <FieldControl id={id} spec={spec} value={value} onChange={onChange} invalid={Boolean(error)} describedBy={describedBy} />
      <div id={describedBy} className="flex flex-col gap-1 text-meta text-text-tertiary">
        {help ? <p>{help}</p> : null}
        {spec.content_language === "vi" ? <p className="text-info">{t("settings.audienceContent")}</p> : null}
        {error ? (
          <p role="alert" className="font-medium text-danger">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  );
}
