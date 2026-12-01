import type { Tone } from "@/shared/ui";

export function accountStatusTone(status: string): Tone {
  return status === "connected" ? "success" : "warning";
}

/** The terminal command that signs an account in (done outside the web UI on purpose). */
export function loginCommand(account: { name: string; method: string }): string {
  const command = account.method === "official" ? "tiktok-auth" : "tiktok-login";
  return `vicecut ${command} ${account.name}`;
}
