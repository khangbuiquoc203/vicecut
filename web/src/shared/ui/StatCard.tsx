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

/** A number and what it counts. No box of its own: a row of them is grouped by its section. */
export function StatCard({ label, value, tone = "default" }: StatCardProps) {
  return (
    <div className="flex flex-col gap-0.5">
      <p className={`font-serif text-h2 tabular-nums ${TONE[tone]}`}>{value}</p>
      <p className="text-meta text-text-tertiary">{label}</p>
    </div>
  );
}
