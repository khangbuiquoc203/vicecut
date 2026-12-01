export interface NumberFieldProps {
  id: string;
  value: number;
  onChange: (value: number) => void;
  min?: number | null;
  max?: number | null;
  step?: number | null;
  unit?: string | null;
  invalid?: boolean;
  describedBy?: string;
}

/** A number input with its unit shown after it. Empty input keeps the last valid number. */
export function NumberField({ id, value, onChange, min, max, step, unit, invalid = false, describedBy }: NumberFieldProps) {
  return (
    <div className="flex items-center gap-2">
      <input
        id={id}
        type="number"
        inputMode="decimal"
        value={Number.isFinite(value) ? value : ""}
        min={min ?? undefined}
        max={max ?? undefined}
        step={step ?? "any"}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        onChange={(event) => {
          if (event.target.value !== "") onChange(Number(event.target.value));
        }}
        className={`h-10 w-32 rounded-sm border bg-surface px-3 text-body tabular-nums text-text ${invalid ? "border-danger" : "border-border-strong"}`}
      />
      {unit ? <span className="text-meta text-text-tertiary">{unit}</span> : null}
    </div>
  );
}
