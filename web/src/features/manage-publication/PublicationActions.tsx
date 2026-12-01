import type { Publication } from "@/entities/publication";

import { PublicationButtons } from "./PublicationButtons";
import { usePublicationActions } from "./usePublicationActions";

export function PublicationActions({ publication }: { publication: Publication }) {
  const action = usePublicationActions(publication.id);
  return (
    <PublicationButtons
      status={publication.status}
      busy={action.isPending}
      error={action.isError ? action.error.message : ""}
      onAction={(name) => action.mutate(name)}
    />
  );
}
