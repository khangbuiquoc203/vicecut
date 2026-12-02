import { Kbd as RadixKbd } from "@radix-ui/themes";

/** A key as it is printed on the keyboard. */
export function Kbd({ children }: { children: string }) {
  return <RadixKbd>{children}</RadixKbd>;
}
