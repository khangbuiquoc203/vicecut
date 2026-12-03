import { Button as RadixButton } from "@radix-ui/themes";
import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";

/** ViceCut's four button roles on Radix variants: one solid accent per screen, quiet greys
 * for the rest, red only for what destroys or rejects. */
const VARIANTS = {
  primary: { variant: "solid", color: undefined },
  secondary: { variant: "surface", color: "gray" },
  ghost: { variant: "ghost", color: "gray" },
  danger: { variant: "soft", color: "red" },
} as const satisfies Record<Variant, { variant: string; color: "gray" | "red" | undefined }>;

export interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "color"> {
  variant?: Variant;
  size?: "sm" | "md";
  loading?: boolean;
}

/** Each screen has exactly one `primary` button. */
export function Button({ variant = "secondary", size = "md", loading = false, disabled, className = "", type = "button", ...rest }: ButtonProps) {
  const look = VARIANTS[variant];
  return (
    <RadixButton
      type={type}
      variant={look.variant}
      color={look.color}
      highContrast={variant === "danger"} // red text on its tint reads at 4.5:1 only at step 12
      size={size === "sm" ? "2" : "3"}
      loading={loading}
      disabled={disabled === true || loading}
      aria-busy={loading || undefined}
      // A Radix ghost button pulls itself out by its padding; ViceCut lays buttons out itself.
      className={`${variant === "ghost" ? "m-0" : ""} ${className}`.trim()}
      {...rest}
    />
  );
}
