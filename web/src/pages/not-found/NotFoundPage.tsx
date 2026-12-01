import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";
import { EmptyState, PageHeader } from "@/shared/ui";

export function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("notFound.title")} />
      <EmptyState
        message={t("notFound.body")}
        action={
          <Link to="/" className="font-medium text-accent-strong hover:underline">
            {t("notFound.home")}
          </Link>
        }
      />
    </div>
  );
}
