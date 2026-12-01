import { useTranslation } from "@/shared/i18n";
import { InlineAlert } from "@/shared/ui";

export function WelcomeStep() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-4 text-body text-text-secondary">
      <p>{t("setup.welcome.intro")}</p>
      <ul className="list-disc pl-5">
        {(["system", "models", "publishing", "streamers", "test"] as const).map((item) => (
          <li key={item}>{t(`setup.welcome.list.${item}`)}</li>
        ))}
      </ul>
      <InlineAlert tone="info">{t("setup.welcome.disclaimer")}</InlineAlert>
    </div>
  );
}
