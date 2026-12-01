export interface SwitchProps {
  id: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  describedBy?: string;
}

/** An on/off toggle (role="switch"); the label is rendered by the caller with `htmlFor={id}`. */
export function Switch({ id, checked, onChange, disabled = false, describedBy }: SwitchProps) {
  return (
    <button
      id={id}
      type="button"
      role="switch"
      aria-checked={checked}
      aria-describedby={describedBy}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border border-transparent transition-colors duration-fast disabled:opacity-60 ${checked ? "bg-accent-strong" : "bg-border-strong"}`}
    >
      <span
        aria-hidden
        className={`inline-block h-5 w-5 rounded-full bg-surface shadow-float transition-transform duration-fast ${checked ? "translate-x-5" : "translate-x-0.5"}`}
      />
    </button>
  );
}
