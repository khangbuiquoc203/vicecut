import { useMutation, useQueryClient } from "@tanstack/react-query";

import { forgetSession } from "@/entities/auth";
import { api, callEmpty } from "@/shared/api";

export interface PasswordChange {
  current: string;
  next: string;
}

/** The server ends every session when the password changes, so the page asks to sign in again. */
export function useChangePassword() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ current, next }: PasswordChange) =>
      callEmpty(api.PUT("/api/v1/auth/password", { body: { current_password: current, new_password: next } })),
    onSuccess: () => forgetSession(client),
  });
}
