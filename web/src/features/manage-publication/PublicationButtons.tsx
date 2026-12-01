import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

import type { PublicationAction } from "./usePublicationActions";

interface PublicationButtonsProps {
  status: string;
  busy: boolean;
  error: string;
  onAction: (action: PublicationAction) => void;
}

/** What the user can do with one post: retry a failed one, release a held one. */
export function PublicationButtons({ status, busy, error, onAction }: PublicationButtonsProps) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-end gap-1">
      {status === "failed" ? (
        <Button size="sm" loading={busy} onClick={() => onAction("retry")}>
          {t("queue.actions.retry")}
        </Button>
      ) : null}
      {status === "held" ? (
        <Button size="sm" variant="primary" loading={busy} onClick={() => onAction("release")}>
          {t("queue.actions.release")}
        </Button>
      ) : null}
      {error ? (
        <p role="alert" className="text-meta text-danger">
          {error}
        </p>
      ) : null}
    </div>
  );
}
