import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Storage = Schemas["StorageOut"];

export const storageKeys = {
  all: ["storage"] as const,
};

/** The data folder's size against the storage limit (measured on every call: a few seconds old
 * at most is fine, so it refreshes each minute while a page shows it). */
export function useStorage() {
  return useQuery({
    queryKey: storageKeys.all,
    queryFn: () => call(api.GET("/api/v1/storage")),
    refetchInterval: 60_000,
  });
}

/** "Almost full" from this share of the limit on. */
export const NEARLY_FULL = 0.9;

export function storageShare(storage: Storage): number | null {
  return storage.limit_bytes > 0 ? storage.used_bytes / storage.limit_bytes : null;
}

/** Full (scans wait) or nearly so: worth a to-do on the dashboard. */
export function storageNeedsAttention(storage: Storage | undefined): boolean {
  const share = storage ? storageShare(storage) : null;
  return storage !== undefined && share !== null && (storage.over_limit || share >= NEARLY_FULL);
}
