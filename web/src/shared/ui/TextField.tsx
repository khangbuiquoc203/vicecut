import { useId, type InputHTMLAttributes } from "react";

export interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
}

export function TextField({ label, className = "", ...rest }: TextFieldProps) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-meta font-medium text-text-secondary">
        {label}
      </label>
      <input
        id={id}
        className={`h-10 rounded-sm border border-border-strong bg-surface px-3 text-body text-text placeholder:text-text-tertiary ${className}`}
        {...rest}
      />
    </div>
  );
}
