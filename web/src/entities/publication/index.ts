import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";
import type { Tone } from "@/shared/ui";

export type Publication = Schemas["PublicationOut"];

export const publicationKeys = {
  all: ["publications"] as const,
  list: () => ["publications", "list"] as const,
};

export function usePublications() {
  return useQuery({
    queryKey: publicationKeys.list(),
    queryFn: () => call(api.GET("/api/v1/publications", { params: { query: { limit: 100 } } })),
  });
}

export function publicationStatusTone(status: string): Tone {
  if (status === "published") return "success";
  if (status === "failed") return "danger";
  if (status === "held") return "warning";
  return "info";
}
