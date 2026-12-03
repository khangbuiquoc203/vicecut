import { Badge as RadixBadge } from "@radix-ui/themes";

export type Tone = "neutral" | "accent" | "success" | "warning" | "danger" | "info";

const COLORS = {
  neutral: "gray",
  accent: "amber",
  success: "green",
  warning: "amber",
  danger: "red",
  info: "blue",
} as const satisfies Record<Tone, string>;

/** A status in words; the colour only backs the words up. High contrast: Radix's step 12 text
 * on its tint, which reads at 4.5:1 where the default step 11 does not. */
export function Badge({ tone = "neutral", children }: { tone?: Tone; children: string }) {
  return (
    <RadixBadge color={COLORS[tone]} highContrast className="shrink-0 whitespace-nowrap">
      {children}
    </RadixBadge>
  );
}
