import { Link } from "@tanstack/react-router";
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

import { useTranslation } from "@/shared/i18n";

interface NavItem {
  to: "/" | "/live" | "/clips" | "/queue" | "/channels" | "/discover" | "/accounts" | "/jobs" | "/settings";
  key: string;
  icon: LucideIcon;
}

const ITEMS: readonly NavItem[] = [
  { to: "/", key: "nav.dashboard", icon: LayoutDashboard },
  { to: "/discover", key: "nav.discover", icon: Compass },
  { to: "/jobs", key: "nav.jobs", icon: ListChecks },
  { to: "/clips", key: "nav.clips", icon: Clapperboard },
  { to: "/queue", key: "nav.queue", icon: CalendarClock },
  { to: "/channels", key: "nav.channels", icon: Radio },
  { to: "/accounts", key: "nav.accounts", icon: UserRound },
  { to: "/live", key: "nav.live", icon: Tv },
  { to: "/settings", key: "nav.settings", icon: Settings },
];

export function Sidebar() {
  const { t } = useTranslation();
  return (
    <nav
      aria-label={t("nav.label")}
      className="flex shrink-0 flex-col gap-1 border-border bg-surface-muted p-3 max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:z-10 max-md:flex-row max-md:overflow-x-auto max-md:border-t md:w-sidebar-collapsed md:border-r xl:w-sidebar"
    >
      <p className="mb-6 hidden items-center gap-2 px-2 font-serif text-h3 font-medium md:flex">
        <img src="/brand-mark.png" alt="" width={32} height={32} className="h-8 w-8 shrink-0" />
        <span className="hidden xl:inline">{t("app.name")}</span>
      </p>
      {ITEMS.map(({ to, key, icon: Icon }) => (
        <Link
          key={to}
          to={to}
          activeOptions={{ exact: to === "/" }}
          className="flex items-center gap-3 rounded-md px-3 py-2 text-body max-md:w-20 max-md:shrink-0 max-md:flex-col max-md:gap-1 max-md:px-1 max-md:py-1.5 text-text-secondary transition-colors duration-fast hover:bg-surface hover:text-text data-[status=active]:bg-surface data-[status=active]:font-medium data-[status=active]:text-text"
        >
          <Icon aria-hidden size={18} />
          <span className="max-w-full truncate whitespace-nowrap max-md:text-meta md:hidden xl:inline">{t(key)}</span>
        </Link>
      ))}
    </nav>
  );
}
