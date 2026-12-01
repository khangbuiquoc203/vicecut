import { JobLink } from "@/entities/job";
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
      {search.isSuccess ? (
        <p className="flex gap-2 text-meta text-text-tertiary">
          {search.data.existing ? t("discover.videos.searchAlready") : t("discover.videos.searchStarted")}
          <JobLink jobId={search.data.job_id} />
        </p>
      ) : null}
      {search.isError ? <p className="text-meta text-danger">{search.error.message}</p> : null}
    </div>
  );
}
