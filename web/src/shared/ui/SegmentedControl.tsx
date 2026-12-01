export interface Segment {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SegmentedControlProps {
  label: string;
  value: string;
  segments: readonly Segment[];
  onChange: (value: string) => void;
}

/** Mutually exclusive choices shown side by side (a radio group). */
export function SegmentedControl({ label, value, segments, onChange }: SegmentedControlProps) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap gap-1 rounded-md border border-border bg-surface-muted p-1">
      {segments.map((segment) => (
        <button
          key={segment.value}
          type="button"
          role="radio"
          aria-checked={segment.value === value}
          disabled={segment.disabled}
          onClick={() => onChange(segment.value)}
          className={`h-8 rounded-sm px-3 text-meta font-medium transition-colors duration-fast disabled:cursor-default ${segment.value === value ? "bg-surface text-text shadow-float" : "text-text-secondary hover:text-text"}`}
        >
          {segment.label}
        </button>
      ))}
    </div>
  );
}
