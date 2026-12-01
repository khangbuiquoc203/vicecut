// Server-Sent Events from GET /api/v1/events. EventSource reconnects by itself and sends
// Last-Event-ID, so the server can replay what was missed.

export type EventName =
  | "engine.state_changed"
  | "clip.status_changed"
  | "clip.rendered"
  | "publication.status_changed"
  | "job.created"
  | "job.progress"
  | "job.finished"
  | "job.log"
  | "settings.changed"
  | "moment.detected"
  | "session.started"
  | "session.ended";

export interface StudioEvent {
  name: EventName;
  payload: Record<string, unknown>;
}

const EVENT_NAMES: readonly EventName[] = [
  "engine.state_changed",
  "clip.status_changed",
  "clip.rendered",
  "publication.status_changed",
  "job.created",
  "job.progress",
  "job.finished",
  "job.log",
  "settings.changed",
  "moment.detected",
  "session.started",
  "session.ended",
];

export interface EventHandlers {
  onEvent: (event: StudioEvent) => void;
  onConnectionChange: (connected: boolean) => void;
}

export function connectEvents(handlers: EventHandlers): () => void {
  const source = new EventSource("/api/v1/events");
  source.onopen = () => handlers.onConnectionChange(true);
  source.onerror = () => handlers.onConnectionChange(false);
  for (const name of EVENT_NAMES) {
    source.addEventListener(name, (message) => {
      handlers.onEvent({ name, payload: parsePayload(message.data) });
    });
  }
  return () => source.close();
}

function parsePayload(raw: unknown): Record<string, unknown> {
  if (typeof raw !== "string") return {};
  try {
    const parsed: unknown = JSON.parse(raw);
    const payload: unknown =
      typeof parsed === "object" && parsed !== null ? Reflect.get(parsed, "payload") : undefined;
    return typeof payload === "object" && payload !== null ? { ...payload } : {};
  } catch {
    return {};
  }
}
