import type { Tone } from "@/shared/ui";

/** Badge colour per clip status: only things the user must act on stand out. */
export function clipStatusTone(status: string): Tone {
  switch (status) {
    case "rendered":
    case "pending_review":
      return "warning";
    case "approved":
    case "scheduled":
    case "publishing":
      return "info";
    case "published":
      return "success";
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}

/** Tabs of the clip library → the statuses each one lists. */
export const CLIP_TABS = {
  pending: ["rendered", "pending_review"],
  scheduled: ["approved", "scheduled", "publishing"],
  published: ["published"],
  rejected: ["rejected", "rejected_auto"],
  all: [],
} as const satisfies Record<string, readonly string[]>;

export type ClipTab = keyof typeof CLIP_TABS;

export function isClipTab(value: unknown): value is ClipTab {
  return typeof value === "string" && value in CLIP_TABS;
}
