import { useNavigate } from "@tanstack/react-router";

import { useSystemFacts } from "@/entities/settings";
import { ChangePasswordCard } from "@/features/change-password";
import { HealthSection } from "@/features/run-health";
import { useSetupActions } from "@/features/setup-wizard";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, InlineAlert, Skeleton } from "@/shared/ui";

/** Values that stay in config.toml: shown read-only. */
export function SystemSection() {
  const { t } = useTranslation();
  const facts = useSystemFacts();
  const navigate = useNavigate();
  const { reopen } = useSetupActions();
  const rerunSetup = () => reopen.mutate(undefined, { onSuccess: () => void navigate({ to: "/setup" }) });
  return (
    <div className="flex flex-col gap-6">
      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-serif text-h3">{t("health.title")}</h2>
          <Button size="sm" loading={reopen.isPending} onClick={rerunSetup}>
            {t("health.openSetup")}
          </Button>
        </div>
        <HealthSection />
      </Card>
      <Card>
        <p className="mb-4 text-body text-text-secondary">{t("settings.system.readOnly")}</p>
        {facts.isPending ? <Skeleton className="h-40" /> : null}
        {facts.isError ? (
          <InlineAlert action={<Button onClick={() => void facts.refetch()}>{t("common.retry")}</Button>}>
            {t("common.loadError", { detail: facts.error.message })}
          </InlineAlert>
        ) : null}
        <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[minmax(0,220px)_1fr]">
          {(facts.data ?? []).map((fact) => (
            <div key={fact.key} className="contents">
              <dt className="text-meta font-medium text-text-tertiary">{t(`settings.system.facts.${fact.key}`, { defaultValue: fact.key })}</dt>
              <dd className="break-all text-body">{fact.value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <ChangePasswordCard />
    </div>
  );
}
