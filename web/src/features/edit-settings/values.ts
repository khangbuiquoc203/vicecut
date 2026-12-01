/** Narrowing helpers: settings values arrive as `unknown` (JSON) and are checked, never cast. */
export function asNumber(value: unknown): number {
  return typeof value === "number" ? value : Number.NaN;
}

export function asBoolean(value: unknown): boolean {
  return value === true;
}

export function asText(value: unknown): string {
  return typeof value === "string" ? value : "";
}

export function asTextList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}
