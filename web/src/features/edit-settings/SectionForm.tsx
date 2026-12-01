import type { ReactNode } from "react";

import { currentValue, type FieldSpec } from "@/entities/settings";
import { useTranslation } from "@/shared/i18n";
import { Card } from "@/shared/ui";

import { groupFields } from "./groups";
import { SettingField } from "./SettingField";
import type { SettingsDraft } from "./useSettingsDraft";

export interface SectionFormProps {
  section: string;
  fields: readonly FieldSpec[];
  form: SettingsDraft;
  /** Extra content (tool buttons, secret inputs) shown at the end of a group, by group key. */
  slots?: Readonly<Record<string, ReactNode>>;
}

export function SectionForm({ section, fields, form, slots = {} }: SectionFormProps) {
  const { t } = useTranslation();
  const render = (spec: FieldSpec) => (
    <SettingField
      key={spec.path}
      spec={spec}
      value={currentValue(form.saved.values, form.draft, spec.path)}
      changed={spec.path in form.draft}
      error={form.fieldErrors[spec.path]}
      onChange={(value) => form.setField(spec.path, value)}
    />
  );
  return (
    <div className="flex flex-col gap-6">
      {groupFields(section, fields).map((group) => (
        <Card key={group.key}>
          {group.key !== "main" ? <h2 className="mb-2 font-serif text-h3 font-medium">{t(`settings.groups.${group.key}`)}</h2> : null}
          {group.basic.map(render)}
          {group.advanced.length > 0 ? (
            <details className="group mt-2">
              <summary className="cursor-pointer py-2 text-meta font-medium text-text-secondary hover:text-text">
                {t("settings.advanced", { count: group.advanced.length })}
              </summary>
              {group.advanced.map(render)}
            </details>
          ) : null}
          {slots[group.key] ? <div className="mt-4 flex flex-col gap-4">{slots[group.key]}</div> : null}
        </Card>
      ))}
    </div>
  );
}
