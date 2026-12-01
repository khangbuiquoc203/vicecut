import type { QueryClient } from "@tanstack/react-query";

import { channelKeys } from "@/entities/channel";
import { clipKeys } from "@/entities/clip";
import { foundVideoKeys } from "@/entities/found-video";
import { jobKeys } from "@/entities/job";
import { publicationKeys } from "@/entities/publication";
import { sessionKeys } from "@/entities/session";
import { settingsKeys } from "@/entities/settings";
import { systemKeys } from "@/entities/system";
import { connectEvents, setConnected, type StudioEvent } from "@/shared/api";

/** Each SSE event updates or invalidates the matching queries. */
export function routeEvent(client: QueryClient, event: StudioEvent): void {
  switch (event.name) {
    case "engine.state_changed": {
      const state = event.payload.state;
      const detail = event.payload.detail;
      if (typeof state === "string") {
        client.setQueryData(systemKeys.engine, { state, detail: typeof detail === "string" ? detail : "" });
      }
      void client.invalidateQueries({ queryKey: systemKeys.dashboard });
      return;
    }
    case "job.created":
    case "job.progress":
      void client.invalidateQueries({ queryKey: jobKeys.all });
      return;
    case "job.log": {
      const jobId = event.payload.job_id;
      if (typeof jobId === "string") void client.invalidateQueries({ queryKey: jobKeys.log(jobId) });
      return;
    }
    case "job.finished":
      for (const key of [jobKeys.all, clipKeys.all, systemKeys.dashboard, foundVideoKeys.all, channelKeys.all]) {
        void client.invalidateQueries({ queryKey: key });
      }
      return;
    case "clip.status_changed":
    case "clip.rendered":
    case "moment.detected":
      void client.invalidateQueries({ queryKey: sessionKeys.all });
      void client.invalidateQueries({ queryKey: clipKeys.all });
      void client.invalidateQueries({ queryKey: systemKeys.dashboard });
      return;
    case "session.started":
    case "session.ended":
      void client.invalidateQueries({ queryKey: sessionKeys.all });
      return;
    case "settings.changed":
      void client.invalidateQueries({ queryKey: settingsKeys.current });
      void client.invalidateQueries({ queryKey: settingsKeys.history });
      return;
    case "publication.status_changed":
      void client.invalidateQueries({ queryKey: publicationKeys.all });
      return;
    default:
      return;
  }
}

export function startRealtime(client: QueryClient): () => void {
  return connectEvents({
    onEvent: (event) => routeEvent(client, event),
    onConnectionChange: setConnected,
  });
}
