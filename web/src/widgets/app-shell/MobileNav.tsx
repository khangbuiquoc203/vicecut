import { Link, useNavigate } from "@tanstack/react-router";
import { Ellipsis } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes } from "react";

import { useTranslation } from "@/shared/i18n";
import { Menu } from "@/shared/ui";

import { NAV_ITEMS } from "./navItems";

const ITEM =
  "flex flex-1 flex-col items-center gap-1 rounded-md px-1 py-1.5 text-meta text-text-secondary data-[status=active]:font-medium data-[status=active]:text-text";

/** The phone's bottom bar: four daily pages, the rest under More. */
export function MobileNav() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const rest = NAV_ITEMS.filter((item) => !item.primary);
  return (
    <nav aria-label={t("nav.label")} className="fixed inset-x-0 bottom-0 z-10 flex gap-1 border-t border-border bg-surface-muted p-2 md:hidden">
      {NAV_ITEMS.filter((item) => item.primary).map(({ to, key, icon: Icon }) => (
        <Link key={to} to={to} activeOptions={{ exact: to === "/" }} className={ITEM}>
          <Icon aria-hidden size={20} />
          <span className="max-w-full truncate">{t(key)}</span>
        </Link>
      ))}
      <Menu
        trigger={<MoreButton label={t("nav.more")} />}
        items={rest.map(({ to, key, icon: Icon }) => ({
          key: to,
          label: t(key),
          icon: <Icon aria-hidden size={16} />,
          onSelect: () => void navigate({ to }),
        }))}
      />
    </nav>
  );
}

const MoreButton = forwardRef<HTMLButtonElement, ButtonHTMLAttributes<HTMLButtonElement> & { label: string }>(function MoreButton(
  { label, ...rest },
  ref,
) {
  return (
    <button ref={ref} type="button" className={ITEM} {...rest}>
      <Ellipsis aria-hidden size={20} />
      <span>{label}</span>
    </button>
  );
});
