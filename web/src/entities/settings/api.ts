import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Settings = Schemas["SettingsOut"];
export type SettingsSchema = Schemas["SettingsSchemaOut"];
export type SettingsUpdate = Schemas["SettingsUpdateOut"];
export type SecretStatus = Schemas["SecretOut"];
export type HistoryEntry = Schemas["HistoryEntryOut"];

export const settingsKeys = {
  all: ["settings"] as const,
  current: ["settings", "current"] as const,
  schema: ["settings", "schema"] as const,
  presets: ["settings", "presets"] as const,
  history: ["settings", "history"] as const,
  secrets: ["settings", "secrets"] as const,
  system: ["settings", "system"] as const,
};

export function useSettings() {
  return useQuery({ queryKey: settingsKeys.current, queryFn: () => call(api.GET("/api/v1/settings")) });
}

export function useSettingsSchema() {
  return useQuery({
    queryKey: settingsKeys.schema,
    queryFn: () => call(api.GET("/api/v1/settings/schema")),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

export function useSettingsPresets() {
  return useQuery({
    queryKey: settingsKeys.presets,
    queryFn: () => call(api.GET("/api/v1/settings/presets")),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

export function useSettingsHistory(enabled: boolean) {
  return useQuery({ queryKey: settingsKeys.history, queryFn: () => call(api.GET("/api/v1/settings/history")), enabled });
}

export function useSecrets() {
  return useQuery({ queryKey: settingsKeys.secrets, queryFn: () => call(api.GET("/api/v1/secrets")) });
}

export function useSystemFacts() {
  return useQuery({ queryKey: settingsKeys.system, queryFn: () => call(api.GET("/api/v1/settings/system")) });
}

/** Saves a `{section: {field: value}}` patch against the latest saved version (no draft involved). */
export function useApplySettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (patch: Record<string, Record<string, unknown>>) => {
      const current = await client.fetchQuery({
        queryKey: settingsKeys.current,
        queryFn: () => call(api.GET("/api/v1/settings")),
        staleTime: 0,
      });
      return call(api.PATCH("/api/v1/settings", { body: patch, headers: { "If-Match": `"${current.version}"` } }));
    },
    onSuccess: (update) => {
      client.setQueryData(settingsKeys.current, update.settings);
      void client.invalidateQueries({ queryKey: settingsKeys.history });
    },
  });
}
