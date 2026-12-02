import { Badge as RadixBadge } from "@radix-ui/themes";

export type Tone = "neutral" | "accent" | "success" | "warning" | "danger" | "info";

const COLORS = {
  neutral: "gray",
  accent: "orange",
  success: "green",
  warning: "amber",
  danger: "red",
  info: "blue",
} as const satisfies Record<Tone, string>;

/** A status in words; the colour only backs the words up. */
export function Badge({ tone = "neutral", children }: { tone?: Tone; children: string }) {
  return (
    <RadixBadge color={COLORS[tone]} className="shrink-0 whitespace-nowrap">
      {children}
    </RadixBadge>
  );
}
