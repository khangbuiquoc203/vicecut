import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type SetupState = Schemas["SetupOut"];
export type Recommendation = Schemas["RecommendationOut"];

export const setupKeys = {
  state: ["setup", "state"] as const,
  recommendation: ["setup", "recommendation"] as const,
};

/** Wizard progress, kept on the server. */
export function useSetup() {
  return useQuery({ queryKey: setupKeys.state, queryFn: () => call(api.GET("/api/v1/setup")) });
}

/** Whisper and LLM models suited to this machine. */
export function useRecommendation() {
  return useQuery({
    queryKey: setupKeys.recommendation,
    queryFn: () => call(api.GET("/api/v1/setup/recommendation")),
    staleTime: 0,
  });
}
