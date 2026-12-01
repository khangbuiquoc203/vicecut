import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

import { useSearchVideos } from "./useFoundVideoActions";

/** Starts a search job now; says where to follow it. */
export function SearchVideosButton() {
  const { t } = useTranslation();
  const search = useSearchVideos();
  return (
    <div className="flex flex-col items-end gap-1">
      <Button size="sm" disabled={search.isPending} onClick={() => search.mutate()}>
        {search.isPending ? t("discover.videos.searching") : t("discover.videos.search")}
      </Button>
      {search.isSuccess ? <p className="text-meta text-text-tertiary">{t("discover.videos.searchStarted")}</p> : null}
      {search.isError ? <p className="text-meta text-danger">{search.error.message}</p> : null}
    </div>
  );
}
