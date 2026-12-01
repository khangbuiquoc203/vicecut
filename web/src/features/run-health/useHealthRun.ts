import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { healthKeys, useHealth } from "@/entities/health";
import { type TrackedJob, useTrackedJob } from "@/entities/job";
import { api, call } from "@/shared/api";

/** The latest report plus a way to run the checks again (they run as a job, with progress). */
export function useHealthRun() {
  const client = useQueryClient();
  const report = useHealth();
  const run: TrackedJob = useTrackedJob(
    () => call(api.POST("/api/v1/health:run")),
    () => void client.invalidateQueries({ queryKey: healthKeys.report }),
  );
  const started = useRef(false);

  // The first visit (nothing checked yet) runs the checks without being asked.
  useEffect(() => {
    if (report.data && report.data.checked_at === null && !started.current) {
      started.current = true;
      run.start();
    }
  }, [report.data, run]);

  return { report, run };
}
