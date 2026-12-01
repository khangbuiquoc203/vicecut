import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Dashboard = Schemas["DashboardOut"];
export type EngineStatus = Schemas["EngineOut"];

export const systemKeys = {
  engine: ["engine"] as const,
  dashboard: ["dashboard"] as const,
  info: ["system", "info"] as const,
};

export function useEngine() {
  return useQuery({ queryKey: systemKeys.engine, queryFn: () => call(api.GET("/api/v1/engine")) });
}

export function useDashboard() {
  return useQuery({ queryKey: systemKeys.dashboard, queryFn: () => call(api.GET("/api/v1/dashboard/summary")) });
}

export function useSystemInfo() {
  return useQuery({
    queryKey: systemKeys.info,
    queryFn: () => call(api.GET("/api/v1/system/info")),
    staleTime: Number.POSITIVE_INFINITY,
  });
}
