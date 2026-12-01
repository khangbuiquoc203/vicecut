import { useSecrets } from "@/entities/settings";
import { Skeleton } from "@/shared/ui";

import { SecretField } from "./SecretField";

/** The secrets a settings group needs (e.g. the Telegram bot token under Notifications). */
export function SecretList({ names }: { names: readonly string[] }) {
  const secrets = useSecrets();
  if (secrets.isPending) return <Skeleton className="h-16" />;
  return (
    <>
      {(secrets.data ?? [])
        .filter((s) => names.includes(s.name))
        .map((secret) => (
          <SecretField key={secret.name} secret={secret} />
        ))}
    </>
  );
}
