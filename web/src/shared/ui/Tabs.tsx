import { Tabs as RadixTabs } from "@radix-ui/themes";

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
      <RadixTabs.List aria-label={label}>
        {items.map((item) => (
          <RadixTabs.Trigger
            key={item.value}
            value={item.value}
            aria-controls={undefined} // the caller renders the panel outside this component
            // Radix prints the label twice (one copy hidden by CSS, to keep the width when it
            // turns bold); the explicit name keeps it single where CSS is not applied.
            aria-label={item.label}
          >
            {item.label}
          </RadixTabs.Trigger>
        ))}
      </RadixTabs.List>
    </RadixTabs.Root>
  );
}
