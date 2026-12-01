import { useState } from "react";

import type { Account } from "@/entities/account";
import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert } from "@/shared/ui";

import { useAccountActions } from "./useAccountMutations";

/** Row actions: re-check the sign-in, remove (confirmed). */
export function AccountActions({ account }: { account: Account }) {
  const { t } = useTranslation();
  const { verify, remove } = useAccountActions(account.id);
  const [confirming, setConfirming] = useState(false);
  const busy = verify.isPending || remove.isPending;

  return (
    <div className="flex flex-wrap justify-end gap-2">
      <Button size="sm" loading={verify.isPending} disabled={busy} onClick={() => verify.mutate()}>
        {t("accounts.actions.verify")}
      </Button>
      <Button size="sm" variant="ghost" disabled={busy} onClick={() => setConfirming(true)}>
        {t("accounts.actions.remove")}
      </Button>
      {verify.isError ? <InlineAlert>{verify.error.message}</InlineAlert> : null}
      <Dialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t("accounts.remove.title", { name: account.name })}
        description={t("accounts.remove.description")}
      >
        {remove.isError ? <InlineAlert>{remove.error.message}</InlineAlert> : null}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirming(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant="danger" loading={remove.isPending} onClick={() => remove.mutate(undefined, { onSuccess: () => setConfirming(false) })}>
            {t("accounts.actions.remove")}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
