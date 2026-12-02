import { Card as RadixCard } from "@radix-ui/themes";
import type { HTMLAttributes } from "react";

/** A Radix card that stays a `<section>`, so a labelled card is a region for screen readers. */
export function Card({ className = "", ...rest }: HTMLAttributes<HTMLElement>) {
  return (
    <RadixCard asChild size="3">
      <section className={className} {...rest} />
    </RadixCard>
  );
}
