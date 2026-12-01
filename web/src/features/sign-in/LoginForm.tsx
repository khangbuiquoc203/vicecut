import { useState, type FormEvent } from "react";

import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert, TextField } from "@/shared/ui";

import { useSignIn } from "./useSignIn";

export function LoginForm() {
  const { t } = useTranslation();
  const [password, setPassword] = useState("");
  const signIn = useSignIn();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    signIn.mutate(password);
  };

  return (
    <form className="flex flex-col gap-4" onSubmit={submit}>
      <TextField
        label={t("auth.password")}
        type="password"
        autoComplete="current-password"
        autoFocus
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
      />
      {signIn.isError ? <InlineAlert>{signIn.error.message}</InlineAlert> : null}
      <Button variant="primary" type="submit" loading={signIn.isPending}>
        {t("auth.signIn")}
      </Button>
    </form>
  );
}
