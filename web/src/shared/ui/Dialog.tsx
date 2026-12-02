import { Dialog as RadixDialog } from "@radix-ui/themes";
import type { ReactNode } from "react";

export interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  children: ReactNode;
}

export function Dialog({ open, onOpenChange, title, description, children }: DialogProps) {
  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      {/* Without a description Radix wants aria-describedby set to undefined on purpose. */}
      <RadixDialog.Content className="max-w-[520px]" {...(description ? {} : { "aria-describedby": undefined })}>
        <RadixDialog.Title className="mb-2">{title}</RadixDialog.Title>
        {description ? (
          <RadixDialog.Description size="2" color="gray">
            {description}
          </RadixDialog.Description>
        ) : null}
        <div className="mt-5">{children}</div>
      </RadixDialog.Content>
    </RadixDialog.Root>
  );
}
