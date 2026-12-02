import { Switch as RadixSwitch } from "@radix-ui/themes";

export interface SwitchProps {
  id: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  describedBy?: string;
}

/** An on/off toggle (role="switch"); the label is rendered by the caller with `htmlFor={id}`. */
export function Switch({ id, checked, onChange, disabled = false, describedBy }: SwitchProps) {
  return <RadixSwitch id={id} checked={checked} onCheckedChange={onChange} disabled={disabled} aria-describedby={describedBy} />;
}
