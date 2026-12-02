import { Monitor, Moon, Sun } from "lucide-react";

import { setAppearanceChoice, useAppearanceChoice, type AppearanceChoice } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { IconButton, Menu } from "@/shared/ui";

const ICONS = { dark: Moon, light: Sun, system: Monitor } as const satisfies Record<AppearanceChoice, unknown>;
const CHOICES: readonly AppearanceChoice[] = ["dark", "light", "system"];

/** Dark, light, or whatever the system uses; the icon shows the current pick. */
export function AppearanceMenu() {
  const { t } = useTranslation();
  const choice = useAppearanceChoice();
  const Current = ICONS[choice];
  return (
    <Menu
      value={choice}
      trigger={
        <IconButton label={`${t("appearance.label")}: ${t(`appearance.${choice}`)}`}>
          <Current aria-hidden size={18} />
        </IconButton>
      }
      items={CHOICES.map((value) => {
        const Icon = ICONS[value];
        return { key: value, label: t(`appearance.${value}`), icon: <Icon aria-hidden size={16} />, onSelect: () => setAppearanceChoice(value) };
      })}
    />
  );
}
