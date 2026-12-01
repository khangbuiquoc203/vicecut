import type { Channel } from "@/entities/channel";
import { useTranslation } from "@/shared/i18n";

import { useManageChannel } from "./useManageChannel";

const LEVELS = [5, 4, 3, 2, 1] as const;

/** 1–5; when several channels are live at once the engine records the highest first. */
export function PrioritySelect({ channel }: { channel: Channel }) {
  const { t } = useTranslation();
  const { setPriority } = useManageChannel(channel.id);
  return (
    <select
      aria-label={t("channels.priorityLabel", { name: channel.name })}
      value={channel.priority}
      disabled={setPriority.isPending}
      onChange={(event) => setPriority.mutate(Number(event.target.value))}
      className="h-8 rounded-sm border border-border-strong bg-surface px-2 text-meta text-text"
    >
      {LEVELS.map((level) => (
        <option key={level} value={level}>
          {t(`channels.priority.${level}`)}
        </option>
      ))}
    </select>
  );
}
