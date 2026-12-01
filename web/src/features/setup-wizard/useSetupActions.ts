import { useMutation, useQueryClient } from "@tanstack/react-query";

import { type SetupState, setupKeys } from "@/entities/setup";
import { api, call } from "@/shared/api";

/** Moving through the wizard; the server keeps the progress, so a reload resumes where you were. */
export function useSetupActions() {
  const client = useQueryClient();
  const remember = (state: SetupState) => client.setQueryData(setupKeys.state, state);
  const moveTo = useMutation({
    mutationFn: (step: string) => call(api.PUT("/api/v1/setup", { body: { step } })),
    onSuccess: remember,
  });
  const complete = useMutation({
    mutationFn: () => call(api.POST("/api/v1/setup:complete")),
    onSuccess: remember,
  });
  const reopen = useMutation({
    mutationFn: () => call(api.POST("/api/v1/setup:reopen")),
    onSuccess: remember,
  });
  return { moveTo, complete, reopen };
}
