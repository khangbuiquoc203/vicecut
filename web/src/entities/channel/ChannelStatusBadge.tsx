import { useTranslation } from "@/shared/i18n";
import { Badge } from "@/shared/ui";

import { channelStatusTone } from "./status";

export function ChannelStatusBadge({ status }: { status: string }) {
  const { t } = useTranslation();
  return <Badge tone={channelStatusTone(status)}>{t(`channels.status.${status}`, { defaultValue: status })}</Badge>;
}
