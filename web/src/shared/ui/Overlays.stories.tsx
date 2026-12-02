import type { Meta, StoryObj } from "@storybook/react-vite";
import { Clapperboard, Compass, Moon, Scissors, Settings, Sun } from "lucide-react";
import { useState } from "react";

import { CommandPalette } from "./CommandPalette";
import { IconButton } from "./IconButton";
import { Kbd } from "./Kbd";
import { Menu } from "./Menu";

function Menus() {
  const [theme, setTheme] = useState("dark");
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-3">
        <Menu
          value={theme}
          trigger={
            <IconButton label="Theme">
              <Moon aria-hidden size={18} />
            </IconButton>
          }
          items={[
            { key: "dark", label: "Dark", icon: <Moon aria-hidden size={16} />, onSelect: () => setTheme("dark") },
            { key: "light", label: "Light", icon: <Sun aria-hidden size={16} />, onSelect: () => setTheme("light") },
          ]}
        />
        <span className="text-body">
          Open the palette with <Kbd>Ctrl K</Kbd>
        </span>
      </div>
    </div>
  );
}

function Palette() {
  const [query, setQuery] = useState("");
  return (
    <CommandPalette
      open
      onOpenChange={() => undefined}
      title="Search and jump"
      placeholder="Go to a page, or paste a YouTube link to scan it"
      empty="Nothing matches."
      query={query}
      onQueryChange={setQuery}
      notice={query === "fail" ? "The scan could not start: this is not a YouTube video." : undefined}
      groups={[
        { heading: "Actions", items: [{ key: "scan", label: "Scan this video", icon: <Scissors aria-hidden size={16} />, onSelect: () => undefined }] },
        {
          heading: "Pages",
          items: [
            { key: "discover", label: "Discover", icon: <Compass aria-hidden size={16} />, hint: "G V", onSelect: () => undefined },
            { key: "clips", label: "Clips", icon: <Clapperboard aria-hidden size={16} />, hint: "G C", onSelect: () => undefined },
            { key: "settings", label: "Settings", icon: <Settings aria-hidden size={16} />, hint: "G S", onSelect: () => undefined },
          ],
        },
      ]}
    />
  );
}

const meta = { title: "Foundations/Overlays", component: Menus } satisfies Meta<typeof Menus>;

export default meta;

export const MenuAndKeys: StoryObj<typeof meta> = {};

export const CommandPaletteOpen: StoryObj<typeof meta> = { render: () => <Palette /> };
