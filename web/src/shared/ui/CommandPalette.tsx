import { Dialog, VisuallyHidden } from "@radix-ui/themes";
import { Command } from "cmdk";
import type { ReactNode } from "react";

export interface PaletteItem {
  key: string;
  label: string;
  icon?: ReactNode;
  /** Shown on the right, e.g. the item's keyboard shortcut. */
  hint?: string;
  /** Other words the filter should find the item by. */
  keywords?: readonly string[];
  /** Shown whatever is typed (an item made from the typed text, such as "Scan this link"). */
  always?: boolean;
  onSelect: () => void;
}

export interface PaletteGroup {
  heading: string;
  items: readonly PaletteItem[];
}

export interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  placeholder: string;
  empty: string;
  query: string;
  onQueryChange: (query: string) => void;
  groups: readonly PaletteGroup[];
  /** A message above the list, e.g. why the last command failed. */
  notice?: string;
}

const GROUP = "[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-3 [&_[cmdk-group-heading]]:text-meta [&_[cmdk-group-heading]]:text-text-secondary";

/** Type to filter, arrows to move, Enter to run, Escape to close. Picking an item closes it. */
export function CommandPalette({ open, onOpenChange, title, placeholder, empty, query, onQueryChange, groups, notice }: CommandPaletteProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      {/* Width by class: Radix's maxWidth prop lives in its utilities.css, which ViceCut does not load. */}
      <Dialog.Content className="max-w-[560px] p-0" aria-describedby={undefined}>
        <VisuallyHidden>
          <Dialog.Title>{title}</Dialog.Title>
        </VisuallyHidden>
        <Command label={title} loop>
          {/* unslop-anything-ignore focus-removed: the open palette is the focus; its caret shows where */}
          <Command.Input
            value={query}
            onValueChange={onQueryChange}
            placeholder={placeholder}
            className="w-full border-b border-border bg-transparent px-4 py-3 text-body text-text outline-none placeholder:text-text-secondary"
          />
          {notice ? (
            <p role="alert" className="border-b border-border px-4 py-2 text-meta text-danger">
              {notice}
            </p>
          ) : null}
          <Command.List className="max-h-96 overflow-y-auto p-2">
            {/* cmdk does not count items shown whatever is typed: none of those, then "nothing matches". */}
            {groups.some((group) => group.items.some((item) => item.always)) ? null : (
              <Command.Empty className="px-3 py-6 text-center text-body text-text-secondary">{empty}</Command.Empty>
            )}
            {groups.map((group) => (
              <Command.Group key={group.heading} heading={group.heading} forceMount={group.items.some((item) => item.always)} className={GROUP}>
                {group.items.map((item) => (
                  <Command.Item
                    key={item.key}
                    value={`${item.key} ${item.label}`}
                    keywords={item.keywords ? [...item.keywords] : undefined}
                    forceMount={item.always}
                    onSelect={() => {
                      item.onSelect();
                      onOpenChange(false);
                    }}
                    className="flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 text-body text-text data-[selected=true]:bg-accent-subtle"
                  >
                    {item.icon}
                    <span className="min-w-0 flex-1 truncate">{item.label}</span>
                    {item.hint ? <span className="text-meta text-text-secondary">{item.hint}</span> : null}
                  </Command.Item>
                ))}
              </Command.Group>
            ))}
          </Command.List>
        </Command>
      </Dialog.Content>
    </Dialog.Root>
  );
}
