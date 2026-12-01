import type { Tone } from "@/shared/ui";

/** Following is the normal state; paused/blocked are the ones worth noticing. */
export function channelStatusTone(status: string): Tone {
  if (status === "following") return "success";
  if (status === "blocked") return "danger";
  if (status === "paused") return "warning";
  return "neutral";
}

/** The channel page on YouTube (by UC id when known, else by @handle). */
export function channelUrl(channel: { channel_id: string; handle: string }): string {
  return channel.channel_id.startsWith("UC")
    ? `https://www.youtube.com/channel/${channel.channel_id}`
    : `https://www.youtube.com/${channel.handle}`;
}
