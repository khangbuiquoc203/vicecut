export interface StatCardProps {
  label: string;
  value: string;
  tone?: "default" | "warning" | "danger" | "success";
}

const TONE: Record<NonNullable<StatCardProps["tone"]>, string> = {
  default: "text-text",
  warning: "text-warning",
  danger: "text-danger",
  success: "text-success",
};

export function StatCard({ label, value, tone = "default" }: StatCardProps) {
  return (
    <div className="rounded-md border border-border bg-surface p-4">
      <p className="text-meta font-medium text-text-tertiary">{label}</p>
      <p className={`mt-2 font-serif text-stat tabular-nums ${TONE[tone]}`}>{value}</p>
    </div>
  );
}
