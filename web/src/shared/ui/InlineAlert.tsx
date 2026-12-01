import type { ReactNode } from "react";

export function InlineAlert({
  tone = "danger",
  children,
  action,
}: {
  tone?: "danger" | "warning" | "info" | "success";
  children: ReactNode;
  action?: ReactNode;
}) {
  const color = { danger: "text-danger", warning: "text-warning", info: "text-info", success: "text-success" }[tone];
  return (
    <div role={tone === "danger" ? "alert" : "status"} className="flex items-start justify-between gap-4 rounded-md border border-border-strong bg-surface p-4">
      <p className={`text-body ${color}`}>{children}</p>
      {action}
    </div>
  );
}
