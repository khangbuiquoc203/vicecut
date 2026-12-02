import { TextArea as RadixTextArea } from "@radix-ui/themes";
import { useId, type ComponentProps } from "react";

export interface TextAreaProps extends Omit<ComponentProps<typeof RadixTextArea>, "id"> {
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
      <RadixTextArea id={id} className={`min-h-28 ${className}`.trim()} {...rest} />
      {hint ? <span className="self-end text-meta tabular-nums text-text-tertiary">{hint}</span> : null}
    </div>
  );
}
