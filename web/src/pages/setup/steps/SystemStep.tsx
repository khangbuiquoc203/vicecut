import { HealthSection } from "@/features/run-health";
import { useTranslation } from "@/shared/i18n";

export function SystemStep() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-4">
      <p className="text-body text-text-secondary">{t("setup.system.intro")}</p>
      <HealthSection />
    </div>
  );
}
