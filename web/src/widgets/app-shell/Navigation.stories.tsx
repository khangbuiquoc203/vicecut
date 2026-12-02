import type { Meta, StoryObj } from "@storybook/react-vite";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import type { ReactNode } from "react";

import { AppearanceMenu } from "./AppearanceMenu";
import { MobileNav } from "./MobileNav";
import { ShortcutsDialog } from "./ShortcutsDialog";
import { Sidebar } from "./Sidebar";

/** Shows ``node`` at /clips inside a router, so the Clips link is the current page. */
function AtClips({ children }: { children: ReactNode }) {
  const root = createRootRoute();
  const page = createRoute({ getParentRoute: () => root, path: "$", component: () => children });
  const router = createRouter({ routeTree: root.addChildren([page]), history: createMemoryHistory({ initialEntries: ["/clips"] }) });
  return <RouterProvider router={router} />;
}

function Desktop() {
  return (
    <AtClips>
      <div className="flex h-[640px] border border-border">
        <Sidebar />
        <div className="flex flex-1 items-start justify-end p-4">
          <AppearanceMenu />
        </div>
      </div>
    </AtClips>
  );
}

const meta = { title: "Widgets/Navigation", component: Desktop } satisfies Meta<typeof Desktop>;

export default meta;

export const SidebarWithGroups: StoryObj<typeof meta> = {};

/** Visible below 768 px wide: narrow the Storybook window to see it. */
export const PhoneBar: StoryObj<typeof meta> = {
  render: () => (
    <AtClips>
      <MobileNav />
    </AtClips>
  ),
};

export const Shortcuts: StoryObj<typeof meta> = { render: () => <ShortcutsDialog open onOpenChange={() => undefined} /> };
