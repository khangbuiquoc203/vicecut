import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Account = Schemas["AccountOut"];

export const accountKeys = { all: ["accounts"] as const };

export function useAccounts() {
  return useQuery({
    queryKey: accountKeys.all,
    queryFn: () => call(api.GET("/api/v1/accounts")),
  });
}
