import * as RadixTabs from "@radix-ui/react-tabs";

export interface TabItem {
  value: string;
  label: string;
}

/** Underline tabs; the content is rendered by the caller for the selected value. */
export function Tabs({
  items,
  value,
  onValueChange,
  label,
}: {
  items: readonly TabItem[];
  value: string;
  onValueChange: (value: string) => void;
  label: string;
}) {
  return (
    <RadixTabs.Root value={value} onValueChange={onValueChange}>
      <RadixTabs.List aria-label={label} className="flex gap-6 border-b border-border">
        {items.map((item) => (
          <RadixTabs.Trigger
            key={item.value}
            value={item.value}
            aria-controls={undefined} // the caller renders the panel outside this component
            className="-mb-px border-b-2 border-transparent pb-2 text-body text-text-secondary transition-colors duration-fast hover:text-text data-[state=active]:border-accent data-[state=active]:font-medium data-[state=active]:text-text"
          >
            {item.label}
          </RadixTabs.Trigger>
        ))}
      </RadixTabs.List>
    </RadixTabs.Root>
  );
}
