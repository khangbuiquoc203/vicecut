import { useId } from "react";

import { useChannels, WATCHED_STATUSES } from "@/entities/channel";
import { useApplySettings, useSettings } from "@/entities/settings";
import { AddChannelDialog } from "@/features/add-channel";
import { useTranslation } from "@/shared/i18n";
import { InlineAlert, Switch } from "@/shared/ui";

export function StreamersStep() {
  const { t } = useTranslation();
  const switchId = useId();
  const channels = useChannels(WATCHED_STATUSES);
  const settings = useSettings();
  const apply = useApplySettings();
  const discovery = settings.data?.values.discovery?.enabled === true;
  const rows = channels.data ?? [];
  return (
    <div className="flex flex-col gap-5">
      <p className="text-body text-text-secondary">{t("setup.streamers.intro")}</p>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="font-medium">{t("setup.streamers.count", { count: rows.length })}</p>
        <AddChannelDialog />
      </div>
      {rows.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {rows.map((row) => (
            <li key={row.id} className="rounded-sm bg-surface-muted px-2 py-1 text-meta">
              {row.name} <span className="text-text-tertiary">{row.handle}</span>
            </li>
          ))}
        </ul>
      ) : null}
      <div className="flex items-center gap-3 rounded-md border border-border p-4">
        <Switch id={switchId} checked={discovery} onChange={(enabled) => apply.mutate({ discovery: { enabled } })} />
        <label htmlFor={switchId}>
          <span className="block font-medium">{t("setup.streamers.discover")}</span>
          <span className="block text-meta text-text-secondary">{t("setup.streamers.discoverHint")}</span>
        </label>
      </div>
      {apply.isError ? <InlineAlert>{apply.error.message}</InlineAlert> : null}
    </div>
  );
}
