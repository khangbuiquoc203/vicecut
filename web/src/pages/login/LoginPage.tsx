import { LoginForm } from "@/features/sign-in";
import { useTranslation } from "@/shared/i18n";
import { Card } from "@/shared/ui";

/** Shown instead of the app while Studio is password protected and this browser has not signed in. */
export function LoginPage() {
  const { t } = useTranslation();
  return (
    <main className="flex min-h-screen items-center justify-center bg-bg px-4">
      <div className="w-full max-w-sm">
        <p className="mb-6 flex items-center justify-center gap-2 font-serif text-h2 font-medium">
          <span aria-hidden className="text-accent">◆</span>
          {t("app.name")}
        </p>
        <Card>
          <h1 className="font-serif text-h3">{t("auth.title")}</h1>
          <p className="mb-4 mt-1 text-body text-text-secondary">{t("auth.subtitle")}</p>
          <LoginForm />
        </Card>
      </div>
    </main>
  );
}
