import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";
import { ProblemState } from "@/shared/ui";

export function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <ProblemState
      title={t("notFound.title")}
      body={t("notFound.body")}
      actions={
        <Link to="/" className="font-medium text-accent-strong hover:underline">
          {t("notFound.home")}
        </Link>
      }
    />
  );
}
