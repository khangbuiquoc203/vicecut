/** The Settings tabs, in order; each has its own URL (/settings/<section>). Scanning finished
 * videos comes first (ADR 0011); the live-only tabs (chat detection, discovery, recording) last. */
export const SETTINGS_SECTIONS = [
  "videos",
  "moments",
  "ai",
  "render",
  "publishing",
  "storage",
  "notifications",
  "detection",
  "discovery",
  "live",
  "system",
] as const;

export type SettingsSection = (typeof SETTINGS_SECTIONS)[number];

export function isSettingsSection(value: string): value is SettingsSection {
  return SETTINGS_SECTIONS.some((section) => section === value);
}
