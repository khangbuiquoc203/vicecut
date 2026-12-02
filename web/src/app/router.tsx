import { createRootRoute, createRoute, createRouter, notFound, redirect } from "@tanstack/react-router";

import { AccountsPage } from "@/pages/accounts";
import { ChannelsPage } from "@/pages/channels";
import { ClipDetailPage } from "@/pages/clip-detail";
import { ClipsPage } from "@/pages/clips";
import { DashboardPage } from "@/pages/dashboard";
import { DiscoverPage } from "@/pages/discover";
import { JobsPage } from "@/pages/jobs";
import { LivePage } from "@/pages/live";
import { ErrorPage } from "@/pages/error";
import { NotFoundPage } from "@/pages/not-found";
import { QueuePage } from "@/pages/queue";
import { SetupPage } from "@/pages/setup";
import { isSettingsSection, SettingsPage } from "@/pages/settings";
import { AppShell } from "@/widgets/app-shell";

const rootRoute = createRootRoute({ component: AppShell, notFoundComponent: NotFoundPage });

const dashboardRoute = createRoute({ getParentRoute: () => rootRoute, path: "/", component: DashboardPage });
/** ``?tab=`` keeps the clip library tab in the URL (Back and the clip page return to it). */
const tabSearch = (search: Record<string, unknown>): { tab?: string } =>
  typeof search.tab === "string" ? { tab: search.tab } : {};
const clipsSearch = (search: Record<string, unknown>): { tab?: string; view?: "table" } => {
  const tab = tabSearch(search);
  return search.view === "table" ? { ...tab, view: "table" } : tab;
};
const clipsRoute = createRoute({ getParentRoute: () => rootRoute, path: "/clips", validateSearch: clipsSearch, component: ClipsPage });
const clipDetailRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/clips/$clipId",
  validateSearch: tabSearch,
  component: function ClipDetailRoute() {
    const { clipId } = clipDetailRoute.useParams();
    return <ClipDetailPage clipId={clipId} />;
  },
});
const queueRoute = createRoute({ getParentRoute: () => rootRoute, path: "/queue", component: QueuePage });
const channelsRoute = createRoute({ getParentRoute: () => rootRoute, path: "/channels", component: ChannelsPage });
const liveRoute = createRoute({ getParentRoute: () => rootRoute, path: "/live", component: LivePage });
const discoverRoute = createRoute({ getParentRoute: () => rootRoute, path: "/discover", component: DiscoverPage });
const accountsRoute = createRoute({ getParentRoute: () => rootRoute, path: "/accounts", component: AccountsPage });
const setupRoute = createRoute({ getParentRoute: () => rootRoute, path: "/setup", component: SetupPage });
const settingsIndexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/settings",
  beforeLoad: () => {
    throw redirect({ to: "/settings/$section", params: { section: "videos" } });
  },
});
const settingsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/settings/$section",
  beforeLoad: ({ params }) => {
    if (!isSettingsSection(params.section)) throw notFound();
  },
  component: function SettingsRoute() {
    const { section } = settingsRoute.useParams();
    return isSettingsSection(section) ? <SettingsPage section={section} /> : null;
  },
});
const jobsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/jobs",
  validateSearch: (search: Record<string, unknown>): { job?: string } =>
    typeof search.job === "string" ? { job: search.job } : {},
  component: JobsPage,
});

const routeTree = rootRoute.addChildren([
  dashboardRoute,
  liveRoute,
  clipsRoute,
  clipDetailRoute,
  queueRoute,
  channelsRoute,
  discoverRoute,
  accountsRoute,
  setupRoute,
  settingsIndexRoute,
  settingsRoute,
  jobsRoute,
]);

// A page that throws shows ErrorPage inside the shell, instead of the router's bare default.
export const router = createRouter({ routeTree, defaultPreload: "intent", defaultErrorComponent: ErrorPage });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
