import { useTranslation } from "@/shared/i18n";
import { Badge } from "@/shared/ui";

import { accountStatusTone } from "./status";

export function AccountStatusBadge({ status }: { status: string }) {
  const { t } = useTranslation();
  return <Badge tone={accountStatusTone(status)}>{t(`accounts.status.${status}`, { defaultValue: status })}</Badge>;
}
