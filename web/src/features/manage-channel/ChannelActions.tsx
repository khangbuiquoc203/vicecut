import { useState } from "react";

import type { Channel } from "@/entities/channel";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert } from "@/shared/ui";

import { useManageChannel } from "./useManageChannel";

/** Row actions: pause/resume, block/unblock, remove (confirmed). */
export function ChannelActions({ channel }: { channel: Channel }) {
  const { t } = useTranslation();
  const { setStatus, remove } = useManageChannel(channel.id);
  const [confirming, setConfirming] = useState(false);
  const busy = setStatus.isPending || remove.isPending;
  const blocked = channel.status === "blocked";

  return (
    <div className="flex flex-wrap justify-end gap-2">
      {channel.status === "following" ? (
        <Button size="sm" disabled={busy} onClick={() => setStatus.mutate("pause")}>
          {t("channels.actions.pause")}
        </Button>
      ) : null}
      {channel.status === "paused" ? (
        <Button size="sm" disabled={busy} onClick={() => setStatus.mutate("follow")}>
          {t("channels.actions.resume")}
        </Button>
      ) : null}
      <Button size="sm" variant="ghost" disabled={busy} onClick={() => setStatus.mutate(blocked ? "follow" : "block")}>
        {blocked ? t("channels.actions.unblock") : t("channels.actions.block")}
      </Button>
      <Button size="sm" variant="ghost" disabled={busy} onClick={() => setConfirming(true)}>
        {t("channels.actions.remove")}
      </Button>
      {setStatus.isError ? <InlineAlert>{setStatus.error.message}</InlineAlert> : null}
      <Dialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t("channels.remove.title", { name: channel.name })}
        description={t("channels.remove.description")}
      >
        {remove.isError ? <InlineAlert>{remove.error.message}</InlineAlert> : null}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirming(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant="danger" loading={remove.isPending} onClick={() => remove.mutate(undefined, { onSuccess: () => setConfirming(false) })}>
            {t("channels.actions.remove")}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
