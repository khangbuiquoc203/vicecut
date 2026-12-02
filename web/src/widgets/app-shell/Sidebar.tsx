import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";

import { NAV_ITEMS, type NavItem } from "./navItems";

const LINK =
  "flex items-center gap-3 rounded-md px-3 py-2 text-body text-text-secondary transition-colors duration-fast hover:bg-surface hover:text-text data-[status=active]:bg-surface data-[status=active]:font-medium data-[status=active]:text-text";

/** The desktop sidebar: the daily pages, then the setup pages. Icons only on mid widths. */
export function Sidebar() {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("nav.label")} className="flex shrink-0 flex-col gap-6 border-r border-border bg-surface-muted p-3 max-md:hidden md:sticky md:top-0 md:h-screen md:w-sidebar-collapsed md:overflow-y-auto xl:w-sidebar">
      <p className="flex items-center gap-2 px-2 font-serif text-h3 font-medium">
        <img src="/brand-mark.png" alt="" width={32} height={32} className="h-8 w-8 shrink-0" />
        <span className="hidden xl:inline">{t("app.name")}</span>
      </p>
      {(["daily", "setup"] as const).map((group) => (
        <Group key={group} title={t(`nav.groups.${group}`)} items={NAV_ITEMS.filter((item) => item.group === group)} />
      ))}
    </nav>
  );
}

function Group({ title, items }: { title: string; items: readonly NavItem[] }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-1">
      <p className="hidden px-3 pb-1 text-meta text-text-secondary xl:block">{title}</p>
      <ul className="flex flex-col gap-1">
        {items.map(({ to, key, icon: Icon }) => (
          <li key={to}>
            <Link to={to} activeOptions={{ exact: to === "/" }} className={LINK} aria-label={t(key)}>
              <Icon aria-hidden size={18} className="shrink-0" />
              <span className="hidden truncate xl:inline">{t(key)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
