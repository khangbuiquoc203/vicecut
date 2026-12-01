import type { HTMLAttributes } from "react";

export function Card({ className = "", ...rest }: HTMLAttributes<HTMLElement>) {
  return <section className={`rounded-lg border border-border bg-surface p-6 ${className}`} {...rest} />;
}
