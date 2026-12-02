import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";
import { Button, ProblemState } from "@/shared/ui";

/** Shown in place of a page that threw while rendering; the app shell around it keeps working. */
export function ErrorPage({ error }: { error: unknown }) {
  const { t } = useTranslation();
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : "";
  return (
    <ProblemState
      title={t("errorPage.title")}
      body={t("errorPage.body")}
      detail={message ? t("errorPage.detail", { message }) : undefined}
      actions={
        <>
          <Button variant="primary" onClick={() => window.location.reload()}>
            {t("errorPage.reload")}
          </Button>
          <Link to="/" className="self-center font-medium text-accent-strong hover:underline">
            {t("errorPage.home")}
          </Link>
        </>
      }
    />
  );
}
