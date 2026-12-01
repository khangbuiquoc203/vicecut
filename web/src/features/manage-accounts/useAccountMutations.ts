import { useMutation, useQueryClient } from "@tanstack/react-query";

import { accountKeys } from "@/entities/account";
import { api, ApiError, call } from "@/shared/api";

export interface AddAccountInput {
  name: string;
  method: "browser" | "official";
}

/** Record an account (signing in happens in a terminal), re-check it, or remove it. */
export function useAddAccount() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ name, method }: AddAccountInput) =>
      call(api.POST("/api/v1/accounts", { body: { name: name.trim(), method } })),
    onSuccess: () => client.invalidateQueries({ queryKey: accountKeys.all }),
  });
}

export function useAccountActions(accountId: string) {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: accountKeys.all });
  const path = { params: { path: { account_id: accountId } } };
  const verify = useMutation({
    mutationFn: () => call(api.POST("/api/v1/accounts/{account_id}:verify", path)),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: async () => {
      const { response } = await api.DELETE("/api/v1/accounts/{account_id}", path);
      if (!response.ok) throw new ApiError(response.status, response.statusText, "");
    },
    onSuccess: refresh,
  });
  return { verify, remove };
}
