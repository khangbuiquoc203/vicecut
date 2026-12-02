import { TextField as RadixTextField } from "@radix-ui/themes";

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

/** A number input with its unit inside it. Empty input keeps the last valid number. */
export function NumberField({ id, value, onChange, min, max, step, unit, invalid = false, describedBy }: NumberFieldProps) {
  return (
    <RadixTextField.Root
      id={id}
      type="number"
      inputMode="decimal"
      value={Number.isFinite(value) ? value : ""}
      min={min ?? undefined}
      max={max ?? undefined}
      step={step ?? "any"}
      color={invalid ? "red" : undefined}
      aria-invalid={invalid || undefined}
      aria-describedby={describedBy}
      onChange={(event) => {
        if (event.target.value !== "") onChange(Number(event.target.value));
      }}
      className="w-40 tabular-nums"
    >
      {unit ? <RadixTextField.Slot side="right">{unit}</RadixTextField.Slot> : null}
    </RadixTextField.Root>
  );
}
