import {
  CalendarClock,
  Clapperboard,
  Compass,
  LayoutDashboard,
  ListChecks,
  Radio,
  Settings,
  Tv,
  UserRound,
  type LucideIcon,
} from "lucide-react";

export type NavPath = "/" | "/discover" | "/jobs" | "/clips" | "/queue" | "/channels" | "/accounts" | "/live" | "/settings";

export interface NavItem {
  to: NavPath;
  key: string;
  icon: LucideIcon;
  /** The second key of "g then …". Never a, r or e: those act on the clip page. */
  shortcut: string;
  group: "daily" | "setup";
  /** In the phone's bottom bar; the others are under More. */
  primary: boolean;
}

/** Every page of the app, in sidebar order: what you do daily first, setting up after. */
export const NAV_ITEMS: readonly NavItem[] = [
  { to: "/", key: "nav.dashboard", icon: LayoutDashboard, shortcut: "d", group: "daily", primary: true },
  { to: "/discover", key: "nav.discover", icon: Compass, shortcut: "v", group: "daily", primary: true },
  { to: "/clips", key: "nav.clips", icon: Clapperboard, shortcut: "c", group: "daily", primary: true },
  { to: "/jobs", key: "nav.jobs", icon: ListChecks, shortcut: "j", group: "daily", primary: true },
  { to: "/queue", key: "nav.queue", icon: CalendarClock, shortcut: "p", group: "daily", primary: false },
  { to: "/channels", key: "nav.channels", icon: Radio, shortcut: "n", group: "setup", primary: false },
  { to: "/accounts", key: "nav.accounts", icon: UserRound, shortcut: "t", group: "setup", primary: false },
  { to: "/live", key: "nav.live", icon: Tv, shortcut: "l", group: "setup", primary: false },
  { to: "/settings", key: "nav.settings", icon: Settings, shortcut: "s", group: "setup", primary: false },
];

/** The page a path belongs to ("/clips/abc" is Clips), for the window title. */
export function navItemFor(path: string): NavItem | undefined {
  if (path === "/") return NAV_ITEMS[0];
  return NAV_ITEMS.find((item) => item.to !== "/" && (path === item.to || path.startsWith(`${item.to}/`)));
}
