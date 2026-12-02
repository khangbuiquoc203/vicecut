import { DataList } from "@radix-ui/themes";
import type { ReactNode } from "react";

export interface Detail {
  label: string;
  value: ReactNode;
}

/** Labelled facts side by side (a description list): score, reason, source, stage, speed. */
export function DetailList({ items }: { items: readonly Detail[] }) {
  return (
    <DataList.Root size="2">
      {items.map((item) => (
        <DataList.Item key={item.label}>
          <DataList.Label className="min-w-24">{item.label}</DataList.Label>
          <DataList.Value>{item.value}</DataList.Value>
        </DataList.Item>
      ))}
    </DataList.Root>
  );
}
