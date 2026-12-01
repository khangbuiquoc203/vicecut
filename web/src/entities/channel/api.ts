import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Channel = Schemas["ChannelOut"];

/** What the Streamers page lists: channels the user chose (suggestions have their own page). */
export const WATCHED_STATUSES = ["following", "paused", "blocked"] as const;
export const SUGGESTED_STATUSES = ["suggested"] as const;
/** Suggestions the user said "Not now" to: listed as hidden, so they can be followed later. */
export const IGNORED_STATUSES = ["ignored"] as const;

export const channelKeys = {
  all: ["channels"] as const,
  list: (statuses: readonly string[]) => ["channels", "list", ...statuses] as const,
};

export function useChannels(statuses: readonly string[]) {
  return useQuery({
    queryKey: channelKeys.list(statuses),
    queryFn: () => call(api.GET("/api/v1/channels", { params: { query: { status: [...statuses] } } })),
  });
}
