import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import type { Job } from "./api";
import { useJob } from "./api";

const FINISHED = new Set(["succeeded", "failed", "cancelled"]);

export function isFinished(status: string): boolean {
  return FINISHED.has(status);
}

export interface TrackedJob {
  start: () => void;
  /** True from the click until the job has finished. */
  running: boolean;
  progress: number;
  step: string;
  /** The finished job, if the last run is over. */
  finished: Job | null;
  /** Why the last run failed (the start request or the job itself). */
  error: string;
}

/** Starts a job and follows it to the end (polling; SSE also keeps the job list fresh). */
export function useTrackedJob(begin: () => Promise<{ job_id: string }>, onFinished?: (job: Job) => void): TrackedJob {
  const [jobId, setJobId] = useState<string | null>(null);
  const starter = useMutation({ mutationFn: begin, onSuccess: (accepted) => setJobId(accepted.job_id) });
  const job = useJob(jobId).data ?? null;
  const done = job !== null && isFinished(job.status);
  const notify = useRef(onFinished);
  notify.current = onFinished;
  const reported = useRef<string | null>(null);

  useEffect(() => {
    if (job !== null && done && reported.current !== job.id) {
      reported.current = job.id;
      notify.current?.(job);
    }
  }, [job, done]);

  const failed = job?.status === "failed" ? (job.error ?? "") : "";
  return {
    start: () => starter.mutate(),
    running: starter.isPending || (jobId !== null && !done),
    progress: job?.progress ?? 0,
    step: job?.step ?? "",
    finished: done ? job : null,
    error: starter.error?.message ?? failed,
  };
}
