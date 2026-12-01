import { Link, useNavigate } from "@tanstack/react-router";
import type { ComponentType } from "react";

import { useHealth } from "@/entities/health";
import { neighbour, stepIndex, useSetup } from "@/entities/setup";
import { ModelsStep } from "@/features/setup-models";
import { useSetupActions, WizardStepper } from "@/features/setup-wizard";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, InlineAlert, PageHeader, Skeleton } from "@/shared/ui";

import { PublishingStep } from "./steps/PublishingStep";
import { StreamersStep } from "./steps/StreamersStep";
import { SystemStep } from "./steps/SystemStep";
import { TestRunStep } from "./steps/TestRunStep";
import { WelcomeStep } from "./steps/WelcomeStep";

const VIEWS: Record<string, ComponentType> = {
  welcome: WelcomeStep,
  system: SystemStep,
  models: ModelsStep,
  publishing: PublishingStep,
  streamers: StreamersStep,
  test_run: TestRunStep,
};

/** The first-run wizard. Progress is saved on the server, so it can be left and resumed. */
export function SetupPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const setup = useSetup();
  const health = useHealth();
  const actions = useSetupActions();
  const state = setup.data;
  if (!state) return <Skeleton className="h-96" />;

  if (state.completed) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={t("setup.title")} subtitle={t("setup.completedSubtitle")} />
        <div className="flex gap-2">
          <Button variant="primary" loading={actions.reopen.isPending} onClick={() => actions.reopen.mutate()}>
            {t("setup.reopen")}
          </Button>
          <Link to="/" className="inline-flex h-10 items-center px-4 text-body text-text-secondary hover:text-text">
            {t("setup.toDashboard")}
          </Link>
        </div>
      </div>
    );
  }

  const View = VIEWS[state.step] ?? WelcomeStep;
  const first = stepIndex(state.steps, state.step) === 0;
  const last = stepIndex(state.steps, state.step) === state.steps.length - 1;
  const blocked = state.step === "system" && health.data?.can_start === false;
  const finish = () => actions.complete.mutate(undefined, { onSuccess: () => void navigate({ to: "/" }) });

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <PageHeader title={t(`setup.steps.${state.step}`)} subtitle={t("setup.subtitle")} />
      <WizardStepper steps={state.steps} current={state.step} />
      <Card>
        <View />
      </Card>
      {blocked ? <InlineAlert>{t("setup.blocked")}</InlineAlert> : null}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button variant="ghost" onClick={finish}>
          {t("setup.skip")}
        </Button>
        <div className="flex gap-2">
          {first ? null : <Button onClick={() => actions.moveTo.mutate(neighbour(state.steps, state.step, -1))}>{t("setup.back")}</Button>}
          {last ? (
            <Button variant="primary" loading={actions.complete.isPending} onClick={finish}>
              {t("setup.finish")}
            </Button>
          ) : (
            <Button
              variant="primary"
              disabled={blocked}
              loading={actions.moveTo.isPending}
              onClick={() => actions.moveTo.mutate(neighbour(state.steps, state.step, 1))}
            >
              {first ? t("setup.start") : t("setup.next")}
            </Button>
          )}
        </div>
      </div>
      {actions.moveTo.isError ? <InlineAlert>{actions.moveTo.error.message}</InlineAlert> : null}
      {actions.complete.isError ? <InlineAlert>{actions.complete.error.message}</InlineAlert> : null}
    </div>
  );
}
