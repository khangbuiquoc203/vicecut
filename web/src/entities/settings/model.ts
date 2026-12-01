import type { Schemas } from "@/shared/api";

export type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };
export type SettingsValues = Schemas["SettingsOut"]["values"];
export type FieldSpec = Schemas["FieldOut"];
export type Preset = Schemas["PresetOut"];
/** Unsaved values by field path (`section.field`); only fields that differ from the server. */
export type Draft = Readonly<Record<string, unknown>>;

export function splitPath(path: string): [string, string] {
  const dot = path.indexOf(".");
  return [path.slice(0, dot), path.slice(dot + 1)];
}

export function savedValue(values: SettingsValues, path: string): unknown {
  const [section, name] = splitPath(path);
  return values[section]?.[name];
}

export function currentValue(values: SettingsValues, draft: Draft, path: string): unknown {
  return path in draft ? draft[path] : savedValue(values, path);
}

export function sameValue(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

/** `{section: {field: value}}`, the shape PATCH /settings and the tools take. */
export function toPatch(draft: Draft): Record<string, Record<string, unknown>> {
  const patch: Record<string, Record<string, unknown>> = {};
  for (const [path, value] of Object.entries(draft)) {
    const [section, name] = splitPath(path);
    patch[section] = { ...patch[section], [name]: value };
  }
  return patch;
}

/** The preset whose knobs the (edited) detection values have, else "custom" (mirrors the server). */
export function presetOf(values: SettingsValues, draft: Draft, presets: readonly Preset[]): string {
  const match = presets.find((preset) =>
    Object.entries(preset.values).every(([name, value]) => currentValue(values, draft, `detection.${name}`) === value),
  );
  return match?.name ?? "custom";
}
