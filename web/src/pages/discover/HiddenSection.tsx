import { useState } from "react";

import { IGNORED_STATUSES, useChannels } from "@/entities/channel";
import { useFoundVideos } from "@/entities/found-video";
import { RestoreVideoButton } from "@/features/review-found-video";
import { FollowButton } from "@/features/review-suggestion";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

/** What the user put aside (dismissed videos, channels told "Not now"), so a click made by
 * mistake can be undone. Folded until asked for; absent when nothing is hidden. */
export function HiddenSection() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const dismissed = useFoundVideos("dismissed").data ?? [];
  const signIn = useFoundVideos("sign_in_required").data ?? []; // never scanned again on its own
  const videos = [...signIn, ...dismissed];
  const channels = useChannels(IGNORED_STATUSES).data ?? [];
  const count = videos.length + channels.length;
  if (count === 0) return null;
  return (
    <section aria-labelledby="hidden" className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-3">
        <h2 id="hidden" className="font-serif text-h3 font-medium">
          {t("discover.hidden.title")}
        </h2>
        <Button size="sm" variant="ghost" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? t("discover.hidden.fold") : t("discover.hidden.show", { count })}
        </Button>
      </div>
      {open ? (
        <ul className="flex flex-col divide-y divide-border rounded-lg border border-border bg-surface">
          {videos.map((video) => (
            <li key={video.video_id} className="flex items-center justify-between gap-3 px-4 py-3">
              <span className="min-w-0">
                <span className="block truncate font-medium">{video.title}</span>
                <span className="text-meta text-text-tertiary">
                  {video.status === "sign_in_required" ? t("discover.hidden.signIn", { channel: video.channel_name }) : video.channel_name}
                </span>
              </span>
              <RestoreVideoButton videoId={video.video_id} />
            </li>
          ))}
          {channels.map((channel) => (
            <li key={channel.id} className="flex items-center justify-between gap-3 px-4 py-3">
              <span className="min-w-0">
                <span className="block truncate font-medium">{channel.name}</span>
                <span className="text-meta text-text-tertiary">{t("discover.hidden.channel", { handle: channel.handle })}</span>
              </span>
              <FollowButton channel={channel} />
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
