import { useAuthSession } from "@/entities/auth";
import { useTranslation } from "@/shared/i18n";
import { Button } from "@/shared/ui";

import { useSignOut } from "./useSignIn";

/** Only shown when Studio is password protected. */
export function SignOutButton() {
  const { t } = useTranslation();
  const session = useAuthSession();
  const signOut = useSignOut();
  if (!session.data?.enabled) return null;
  return (
    <Button size="sm" variant="ghost" loading={signOut.isPending} onClick={() => signOut.mutate()}>
      {t("auth.signOut")}
    </Button>
  );
}
