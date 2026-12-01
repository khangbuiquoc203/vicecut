import type { ReactNode } from "react";

/** Monochrome line-art + one sentence + one action. */
export function EmptyState({ message, action }: { message: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-4 rounded-lg border border-dashed border-border-strong px-6 py-12 text-center">
      <svg aria-hidden width="48" height="48" viewBox="0 0 48 48" className="text-text-tertiary">
        <path d="M24 4 44 24 24 44 4 24Z" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M17 24h14M24 17v14" stroke="currentColor" strokeWidth="1.5" />
      </svg>
      <p className="max-w-md text-body text-text-secondary">{message}</p>
      {action}
    </div>
  );
}
