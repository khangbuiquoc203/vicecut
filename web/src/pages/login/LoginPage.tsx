import { LoginForm } from "@/features/sign-in";
import { useTranslation } from "@/shared/i18n";
import { Card } from "@/shared/ui";

/** Shown instead of the app while Studio is password protected and this browser has not signed in. */
export function LoginPage() {
  const { t } = useTranslation();
  return (
    <main className="flex min-h-screen items-center justify-center bg-bg px-4">
      <div className="w-full max-w-sm">
        <p className="mb-6 flex flex-col items-center gap-3 font-serif text-h2 font-medium">
          <img src="/brand-mark.png" alt="" width={64} height={64} className="h-16 w-16" />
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
