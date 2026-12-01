import { useId, type TextareaHTMLAttributes } from "react";

export interface TextAreaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string;
  /** Shown under the field on the right, e.g. a character counter. */
  hint?: string;
}

export function TextArea({ label, hint, className = "", ...rest }: TextAreaProps) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-meta font-medium text-text-secondary">
        {label}
      </label>
      <textarea
        id={id}
        className={`min-h-28 rounded-sm border border-border-strong bg-surface px-3 py-2 text-body text-text placeholder:text-text-tertiary ${className}`}
        {...rest}
      />
      {hint ? <span className="self-end text-meta tabular-nums text-text-tertiary">{hint}</span> : null}
    </div>
  );
}
