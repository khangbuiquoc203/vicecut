import { useTranslation } from "@/shared/i18n";
import { Badge, type Tone } from "@/shared/ui";

const TONES: Record<string, Tone> = { immediate: "neutral", new_sessions: "info", engine_restart: "warning" };

/** When a change takes effect, straight from the settings schema. Most fields apply at once, so
 * that case shows nothing; only a change that waits for something is labelled. */
export function ApplyBadge({ level }: { level: string }) {
  const { t } = useTranslation();
  if (level === "immediate") return null;
  return <Badge tone={TONES[level] ?? "neutral"}>{t(`settings.apply.${level}`, { defaultValue: level })}</Badge>;
}
