import { useTranslation } from "@/shared/i18n";
import { Badge } from "@/shared/ui";

import { clipStatusTone } from "./status";

export function ClipStatusBadge({ status }: { status: string }) {
  const { t } = useTranslation();
  return <Badge tone={clipStatusTone(status)}>{t(`clips.status.${status}`, { defaultValue: status })}</Badge>;
}
