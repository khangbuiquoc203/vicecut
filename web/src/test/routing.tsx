import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import type { ReactNode } from "react";

/** Renders ``node`` at "/" inside a router whose other paths show their own path (so a test can
 * follow a link and see where it went). */
export function InRouter({ children }: { children: ReactNode }) {
  const root = createRootRoute();
  const home = createRoute({ getParentRoute: () => root, path: "/", component: () => children });
  const elsewhere = createRoute({
    getParentRoute: () => root,
    path: "$",
    component: function Elsewhere() {
      return <p>at {window.location.pathname}</p>;
    },
  });
  const router = createRouter({ routeTree: root.addChildren([home, elsewhere]), history: createMemoryHistory({ initialEntries: ["/"] }) });
  return <RouterProvider router={router} />;
}
