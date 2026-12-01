import { useState, type FormEvent } from "react";

import { useAuthSession } from "@/entities/auth";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, InlineAlert, TextField } from "@/shared/ui";

import { useChangePassword } from "./useChangePassword";

/** Set the Studio password, or change it. Needed before listening beyond this machine. */
export function ChangePasswordCard() {
  const { t } = useTranslation();
  const enabled = useAuthSession().data?.enabled === true;
  const change = useChangePassword();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const mismatch = repeat !== "" && repeat !== next;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!mismatch) change.mutate({ current, next });
  };

  return (
    <Card>
      <h2 className="font-serif text-h3">{t("auth.password")}</h2>
      <p className="mb-4 mt-1 text-body text-text-secondary">{enabled ? t("auth.change.hint") : t("auth.set.hint")}</p>
      <form className="flex max-w-sm flex-col gap-4" onSubmit={submit}>
        {enabled ? (
          <TextField label={t("auth.current")} type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
        ) : null}
        <TextField label={t("auth.new")} type="password" autoComplete="new-password" minLength={8} value={next} onChange={(e) => setNext(e.target.value)} required />
        <TextField label={t("auth.repeat")} type="password" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required />
        {mismatch ? <InlineAlert>{t("auth.mismatch")}</InlineAlert> : null}
        {change.isError ? <InlineAlert>{change.error.message}</InlineAlert> : null}
        <div>
          <Button variant="primary" type="submit" loading={change.isPending} disabled={mismatch}>
            {enabled ? t("auth.change.submit") : t("auth.set.submit")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
