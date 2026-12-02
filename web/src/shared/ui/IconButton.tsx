import { IconButton as RadixIconButton } from "@radix-ui/themes";
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";

export interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "color" | "children"> {
  /** What the button does, for screen readers and the tooltip: an icon alone says nothing. */
  label: string;
  children: ReactNode;
}

/** A quiet square button holding one icon. Forwards its ref so a menu can open from it. */
export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton({ label, children, type = "button", ...rest }, ref) {
  return (
    <RadixIconButton ref={ref} type={type} variant="ghost" color="gray" size="2" aria-label={label} title={label} className="m-0" {...rest}>
      {children}
    </RadixIconButton>
  );
});
