/** A placeholder block shaped like the content it stands for (no full-page spinner). */
export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div aria-hidden className={`animate-pulse rounded-sm bg-surface-muted ${className}`} />;
}
