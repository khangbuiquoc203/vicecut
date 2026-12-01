import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Session = Schemas["SessionOut"];

export const sessionKeys = { all: ["sessions"] as const };

/** What the engine is recording right now. SSE invalidates it; polling covers a dropped stream. */
const POLL_MS = 10_000;

export function useSessions() {
  return useQuery({
    queryKey: sessionKeys.all,
    queryFn: () => call(api.GET("/api/v1/sessions")),
    refetchInterval: POLL_MS,
  });
}
