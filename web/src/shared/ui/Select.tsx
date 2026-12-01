import type { SelectHTMLAttributes } from "react";

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "onChange"> {
  options: readonly SelectOption[];
  onChange: (value: string) => void;
}

export function Select({ options, onChange, className = "", ...rest }: SelectProps) {
  return (
    <select
      onChange={(event) => onChange(event.target.value)}
      className={`h-10 rounded-sm border border-border-strong bg-surface px-3 text-body text-text ${className}`}
      {...rest}
    >
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}
