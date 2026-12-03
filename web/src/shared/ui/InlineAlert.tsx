import { Callout } from "@radix-ui/themes";
import type { ReactNode } from "react";

type AlertTone = "danger" | "warning" | "info" | "success";

const COLORS = { danger: "red", warning: "amber", info: "blue", success: "green" } as const satisfies Record<AlertTone, string>;

/** A message in the page with its next step beside it (retry, open, undo). */
export function InlineAlert({ tone = "danger", children, action }: { tone?: AlertTone; children: ReactNode; action?: ReactNode }) {
  return (
    <Callout.Root color={COLORS[tone]} highContrast role={tone === "danger" ? "alert" : "status"}>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <Callout.Text>{children}</Callout.Text>
        {action}
      </div>
    </Callout.Root>
  );
}
