import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import { type SecretStatus, settingsKeys } from "@/entities/settings";
import { api, call, callEmpty } from "@/shared/api";
import { formatDateTime } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

/** Write-only: the value is never shown or sent back; only "set / not set" and where from. */
export function SecretField({ secret }: { secret: SecretStatus }) {
  const { t } = useTranslation();
  const id = useId();
  const client = useQueryClient();
  const [value, setValue] = useState("");
  const path = { params: { path: { name: secret.name } } };
  const done = () => {
    setValue("");
    void client.invalidateQueries({ queryKey: settingsKeys.secrets });
  };
  const save = useMutation({
    mutationFn: () => call(api.PUT("/api/v1/secrets/{name}", { ...path, body: { value } })),
    onSuccess: done,
  });
  const remove = useMutation({ mutationFn: () => callEmpty(api.DELETE("/api/v1/secrets/{name}", path)), onSuccess: done });
  const fromEnv = secret.source === "environment";
  const status = fromEnv
    ? t("settings.secrets.fromEnv", { env: secret.env_var })
    : secret.is_set
      ? t("settings.secrets.set", { date: formatDateTime(secret.updated_at) })
      : t("settings.secrets.notSet");
  const failure = save.error ?? remove.error;
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="font-medium">
        {t(`settings.secrets.names.${secret.name}`, { defaultValue: secret.name })}
      </label>
      <div className="flex flex-wrap items-center gap-2">
        <input
          id={id}
          type="password"
          autoComplete="off"
          value={value}
          disabled={fromEnv}
          placeholder={secret.is_set ? "••••••••" : ""}
          onChange={(e) => setValue(e.target.value)}
          className="h-10 w-full max-w-sm rounded-sm border border-border-strong bg-surface px-3 text-body disabled:opacity-60"
        />
        <Button size="sm" disabled={fromEnv || !value.trim()} loading={save.isPending} onClick={() => save.mutate()}>
          {secret.is_set ? t("settings.secrets.replace") : t("settings.secrets.save")}
        </Button>
        {secret.source === "vault" ? (
          <Button size="sm" variant="ghost" loading={remove.isPending} onClick={() => remove.mutate()}>
            {t("settings.secrets.remove")}
          </Button>
        ) : null}
      </div>
      <p className="text-meta text-text-tertiary">{status}</p>
      {failure ? <InlineAlert>{failure.message}</InlineAlert> : null}
    </div>
  );
}
