import { DropdownMenu } from "@radix-ui/themes";
import type { ReactElement, ReactNode } from "react";

export interface MenuItem {
  key: string;
  label: string;
  icon?: ReactNode;
  onSelect: () => void;
}

export interface MenuProps {
  /** The button that opens the menu (a Button or IconButton). */
  trigger: ReactElement;
  items: readonly MenuItem[];
  /** With a value the items are one choice (radio items), the chosen one marked. */
  value?: string;
}

/** A dropdown menu: arrow keys move, Enter picks, Escape closes, focus returns to the trigger. */
export function Menu({ trigger, items, value }: MenuProps) {
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger>{trigger}</DropdownMenu.Trigger>
      <DropdownMenu.Content align="end" variant="soft">
        {value === undefined ? (
          items.map((item) => (
            <DropdownMenu.Item key={item.key} onSelect={item.onSelect}>
              <Label item={item} />
            </DropdownMenu.Item>
          ))
        ) : (
          <DropdownMenu.RadioGroup value={value}>
            {items.map((item) => (
              <DropdownMenu.RadioItem key={item.key} value={item.key} onSelect={item.onSelect}>
                <Label item={item} />
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        )}
      </DropdownMenu.Content>
    </DropdownMenu.Root>
  );
}

function Label({ item }: { item: MenuItem }) {
  return (
    <span className="flex items-center gap-2">
      {item.icon}
      {item.label}
    </span>
  );
}
