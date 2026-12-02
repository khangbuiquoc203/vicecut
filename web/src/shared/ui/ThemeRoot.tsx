import { Theme } from "@radix-ui/themes";
import { useEffect, type ReactNode } from "react";

export type Appearance = "light" | "dark";

/** The Radix Themes root with ViceCut's settings (ADR 0014). The page root gets the same
 * `light` / `dark` class, so the tokens also apply to what renders outside this tree: the
 * body behind it and dialogs portalled to the end of the page. */
export function ThemeRoot({ appearance, children }: { appearance: Appearance; children: ReactNode }) {
  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle("dark", appearance === "dark");
    root.classList.toggle("light", appearance === "light");
  }, [appearance]);
  return (
    <Theme appearance={appearance} accentColor="orange" grayColor="mauve" radius="medium" hasBackground={false}>
      {children}
    </Theme>
  );
}
