import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type HealthReport = Schemas["HealthOut"];
export type HealthCheckResult = Schemas["CheckOut"];

export const healthKeys = { report: ["health", "report"] as const };

/** The latest report; empty (`checked_at: null`) until the first run. */
export function useHealth() {
  return useQuery({ queryKey: healthKeys.report, queryFn: () => call(api.GET("/api/v1/health")) });
}
