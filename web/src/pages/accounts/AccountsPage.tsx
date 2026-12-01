import { AccountStatusBadge, loginCommand, useAccounts } from "@/entities/account";
import { AccountActions, AddAccountDialog } from "@/features/manage-accounts";
import { useTranslation } from "@/shared/i18n";
import { formatDateTime } from "@/shared/lib";
import { Button, Card, EmptyState, InlineAlert, PageHeader, Skeleton } from "@/shared/ui";

/** The TikTok accounts clips are posted to. Signing in happens in a terminal. */
export function AccountsPage() {
  const { t } = useTranslation();
  const accounts = useAccounts();
  const rows = accounts.data ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("accounts.title")} subtitle={t("accounts.subtitle")} actions={<AddAccountDialog />} />
      {accounts.isError ? (
        <InlineAlert action={<Button onClick={() => void accounts.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: accounts.error.message })}
        </InlineAlert>
      ) : null}
      {accounts.isPending ? <Skeleton className="h-32" /> : null}
      {!accounts.isPending && rows.length === 0 && !accounts.isError ? <EmptyState message={t("accounts.empty")} /> : null}
      <ul className="flex flex-col gap-4">
        {rows.map((account) => (
          <li key={account.id}>
            <Card className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-medium">{account.name}</p>
                  <p className="text-meta text-text-tertiary">
                    {t(`accounts.method.${account.method}`)} · {t("accounts.added", { date: formatDateTime(account.created_at) })}
                  </p>
                </div>
                <AccountStatusBadge status={account.status} />
                <AccountActions account={account} />
              </div>
              {account.status === "needs_login" ? (
                <div className="rounded-md bg-surface-muted p-4 text-body text-text-secondary">
                  <p>{t(`accounts.login.${account.method}`)}</p>
                  <code className="mt-2 block overflow-x-auto whitespace-nowrap rounded-sm border border-border bg-surface px-3 py-2 text-meta text-text">
                    {loginCommand(account)}
                  </code>
                </div>
              ) : null}
            </Card>
          </li>
        ))}
      </ul>
      <InlineAlert tone="warning">{t("accounts.experimental")}</InlineAlert>
      <p className="text-meta text-text-tertiary">{t("accounts.dryRunNote")}</p>
    </div>
  );
}
