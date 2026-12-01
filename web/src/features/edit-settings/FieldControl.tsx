import type { FieldSpec } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { NumberField, Select, Slider, Switch, TagInput } from "@/shared/ui";

import { asBoolean, asNumber, asText, asTextList } from "./values";

export interface FieldControlProps {
  id: string;
  spec: FieldSpec;
  value: unknown;
  onChange: (value: unknown) => void;
  invalid: boolean;
  describedBy: string;
}

const INPUT = "w-full max-w-md rounded-sm border bg-surface px-3 text-body text-text";

/** The input matching the field's kind; limits come from the schema, never from the UI. */
export function FieldControl({ id, spec, value, onChange, invalid, describedBy }: FieldControlProps) {
  const { t } = useTranslation();
  const border = invalid ? "border-danger" : "border-border-strong";
  switch (spec.kind) {
    case "bool":
      return <Switch id={id} checked={asBoolean(value)} onChange={onChange} describedBy={describedBy} />;
    case "enum": {
      const options = spec.choices.map((choice) => ({
        value: choice,
        label: t(`settings.choices.${spec.path}.${choice}`, { defaultValue: choice }),
      }));
      return <Select id={id} value={asText(value)} options={options} onChange={onChange} aria-describedby={describedBy} />;
    }
    case "int":
    case "float":
      if (spec.slider && spec.minimum != null && spec.maximum != null && spec.step != null) {
        return <Slider id={id} value={asNumber(value)} min={spec.minimum} max={spec.maximum} step={spec.step} onChange={onChange} describedBy={describedBy} />;
      }
      return <NumberField id={id} value={asNumber(value)} onChange={onChange} min={spec.minimum} max={spec.maximum} step={spec.step} unit={spec.unit} invalid={invalid} describedBy={describedBy} />;
    case "tags":
      return (
        <TagInput
          id={id}
          value={asTextList(value)}
          onChange={onChange}
          placeholder={t("settings.tagPlaceholder")}
          removeLabel={(tag) => t("settings.removeTag", { tag })}
          describedBy={describedBy}
        />
      );
    case "text":
      return <textarea id={id} value={asText(value)} rows={4} aria-invalid={invalid || undefined} aria-describedby={describedBy} onChange={(e) => onChange(e.target.value)} className={`${INPUT} ${border} min-h-24 py-2`} />;
    default:
      return <input id={id} value={asText(value)} aria-invalid={invalid || undefined} aria-describedby={describedBy} onChange={(e) => onChange(e.target.value)} className={`${INPUT} ${border} h-10`} />;
  }
}
