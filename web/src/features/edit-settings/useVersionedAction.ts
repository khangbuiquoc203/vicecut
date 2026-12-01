import { useMutation, useQueryClient } from "@tanstack/react-query";

import { type SettingsUpdate, settingsKeys } from "@/entities/settings";

/** Reset / restore: a server-side change made against the version on screen (If-Match). */
export function useVersionedAction<T>(run: (input: T, ifMatch: string) => Promise<SettingsUpdate>, version: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: T) => run(input, `"${version}"`),
    onSuccess: (update) => {
      client.setQueryData(settingsKeys.current, update.settings);
      void client.invalidateQueries({ queryKey: settingsKeys.history });
    },
  });
}
