import { useQuery, type QueryClient } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type AuthSession = Schemas["AuthSessionOut"];

export const authKeys = { session: ["auth", "session"] as const };

/** Whether Studio asks for a password and whether this browser has signed in. */
export function useAuthSession() {
  return useQuery({
    queryKey: authKeys.session,
    queryFn: () => call(api.GET("/api/v1/auth/session")),
    staleTime: 0,
    retry: false,
  });
}

/** After sign-out or a password change: drop everything fetched while signed in, then re-check. */
export async function forgetSession(client: QueryClient): Promise<void> {
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== authKeys.session[0] });
  await client.invalidateQueries({ queryKey: authKeys.session });
}
