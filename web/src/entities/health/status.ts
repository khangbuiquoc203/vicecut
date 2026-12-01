import type { Tone } from "@/shared/ui";

/** Passing checks are calm; a failing one shows how much it matters. */
export function healthTone(state: string): Tone {
  if (state === "ok") return "success";
  if (state === "blocker") return "danger";
  if (state === "warning") return "warning";
  return "info";
}
