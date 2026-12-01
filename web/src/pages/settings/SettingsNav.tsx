import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";

import { SETTINGS_SECTIONS } from "./sections";

/** Vertical on desktop, a horizontally scrolling tab row on phones. */
export function SettingsNav() {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("settings.navLabel")} className="max-lg:-mx-4 max-lg:overflow-x-auto max-lg:px-4">
      <ul className="flex gap-1 lg:flex-col">
        {SETTINGS_SECTIONS.map((section) => (
          <li key={section}>
            <Link
              to="/settings/$section"
              params={{ section }}
              className="block whitespace-nowrap rounded-md px-3 py-2 text-body text-text-secondary transition-colors duration-fast hover:bg-surface-muted hover:text-text data-[status=active]:bg-surface-muted data-[status=active]:font-medium data-[status=active]:text-text"
            >
              {t(`settings.sections.${section}`)}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
