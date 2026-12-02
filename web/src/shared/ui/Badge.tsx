export type Tone = "neutral" | "accent" | "success" | "warning" | "danger" | "info";

const TONES: Record<Tone, string> = {
  neutral: "bg-surface-muted text-text-secondary",
  accent: "bg-accent-subtle text-text",
  success: "bg-surface-muted text-success",
  warning: "bg-surface-muted text-warning",
  danger: "bg-surface-muted text-danger",
  info: "bg-surface-muted text-info",
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: string }) {
  return (
    <span className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-sm px-2 py-0.5 text-meta font-medium ${TONES[tone]}`}>
      {children}
    </span>
  );
}
