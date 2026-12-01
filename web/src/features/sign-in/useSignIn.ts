import { useMutation, useQueryClient } from "@tanstack/react-query";

import { authKeys, forgetSession } from "@/entities/auth";
import { api, callEmpty } from "@/shared/api";

/** Sign in with the Studio password; the server answers with the session cookies. */
export function useSignIn() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (password: string) => callEmpty(api.POST("/api/v1/auth/login", { body: { password } })),
    onSuccess: () => client.invalidateQueries({ queryKey: authKeys.session }),
  });
}

/** Sign out and forget everything fetched while signed in. */
export function useSignOut() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => callEmpty(api.POST("/api/v1/auth/logout")),
    onSuccess: () => forgetSession(client),
  });
}
