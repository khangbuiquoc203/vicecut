import type { Tone } from "@/shared/ui";

export function jobStatusTone(status: string): Tone {
  switch (status) {
    case "running":
      return "info";
    case "succeeded":
      return "success";
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}
