import { TextField as RadixTextField } from "@radix-ui/themes";
import { useId, type ComponentProps } from "react";

export interface TextFieldProps extends Omit<ComponentProps<typeof RadixTextField.Root>, "size" | "id"> {
  label: string;
}

/** A labelled text input. */
export function TextField({ label, ...rest }: TextFieldProps) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-meta font-medium text-text-secondary">
        {label}
      </label>
      <RadixTextField.Root id={id} size="2" {...rest} />
    </div>
  );
}
