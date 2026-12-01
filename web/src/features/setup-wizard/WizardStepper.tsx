import { stepIndex } from "@/entities/setup";
import { useTranslation } from "@/shared/i18n";

/** "1 Welcome · 2 System check · …": where you are, not a way to jump ahead. */
export function WizardStepper({ steps, current }: { steps: readonly string[]; current: string }) {
  const { t } = useTranslation();
  const at = stepIndex(steps, current);
  return (
    <ol aria-label={t("setup.stepsLabel")} className="flex flex-wrap gap-x-5 gap-y-2 text-meta">
      {steps.map((step, index) => (
        <li
          key={step}
          aria-current={index === at ? "step" : undefined}
          className={index === at ? "font-medium text-text" : index < at ? "text-text-secondary" : "text-text-tertiary"}
        >
          <span aria-hidden className="mr-1.5 tabular-nums">
            {index < at ? "✓" : index + 1}
          </span>
          {t(`setup.steps.${step}`)}
        </li>
      ))}
    </ol>
  );
}
