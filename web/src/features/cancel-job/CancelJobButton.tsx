import { useMutation, useQueryClient } from "@tanstack/react-query";

import { jobKeys } from "@/entities/job";
import { api, call } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

/** Stops a queued or running job; the job's own state then shows "Cancelled". */
export function CancelJobButton({ jobId }: { jobId: string }) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const cancel = useMutation({
    mutationFn: () => call(api.POST("/api/v1/jobs/{job_id}:cancel", { params: { path: { job_id: jobId } } })),
    onSettled: () => client.invalidateQueries({ queryKey: jobKeys.all }),
  });
  return (
    <Button variant="secondary" onClick={() => cancel.mutate()} loading={cancel.isPending}>
      {cancel.isPending ? t("jobs.cancelling") : t("jobs.cancelJob")}
    </Button>
  );
}
