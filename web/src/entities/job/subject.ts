import type { Job } from "./api";

const VIDEO_ID = /(?:v=|youtu\.be\/|\/live\/|\/shorts\/)([\w-]{11})/;

/** What a job works on, for its row: the video's title when known, else the video id or link. */
export function jobSubject(job: Job): string | null {
  const title = job.params["title"];
  if (title) return title;
  const url = job.params["url"];
  if (!url) return null;
  return VIDEO_ID.exec(url)?.[1] ?? url;
}
