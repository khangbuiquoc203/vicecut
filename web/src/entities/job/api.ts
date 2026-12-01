import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/shared/api";

export type Job = Schemas["JobOut"];

export const jobKeys = {
  all: ["jobs"] as const,
  list: () => ["jobs", "list"] as const,
  log: (jobId: string) => ["jobs", "log", jobId] as const,
};

const FINISHED = new Set(["succeeded", "failed", "cancelled"]);
const JOB_POLL_MS = 700;

/** One job, polled while it runs (SSE also invalidates it); idle while no id is given. */
export function useJob(jobId: string | null) {
  return useQuery({
    queryKey: ["jobs", "one", jobId],
    enabled: jobId !== null,
    queryFn: () => call(api.GET("/api/v1/jobs/{job_id}", { params: { path: { job_id: jobId ?? "" } } })),
    refetchInterval: (query) => (query.state.data && FINISHED.has(query.state.data.status) ? false : JOB_POLL_MS),
  });
}

export function useJobs() {
  return useQuery({
    queryKey: jobKeys.list(),
    queryFn: () => call(api.GET("/api/v1/jobs", { params: { query: { limit: 50 } } })),
  });
}

/** The job's short log (newest 200 lines); SSE `job.log` invalidates it while the job runs. */
export function useJobLog(jobId: string | null) {
  return useQuery({
    queryKey: jobKeys.log(jobId ?? ""),
    enabled: jobId !== null,
    queryFn: () => call(api.GET("/api/v1/jobs/{job_id}/events", { params: { path: { job_id: jobId ?? "" } } })),
  });
}
