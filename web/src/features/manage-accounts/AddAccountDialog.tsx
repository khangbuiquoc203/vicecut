import { useState, type FormEvent } from "react";

import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert, SegmentedControl, TextField } from "@/shared/ui";

import { useAddAccount, type AddAccountInput } from "./useAccountMutations";

export function AddAccountDialog() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [method, setMethod] = useState<AddAccountInput["method"]>("browser");
  const add = useAddAccount();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    add.mutate(
      { name, method },
      {
        onSuccess: () => {
          setName("");
          setOpen(false);
        },
      },
    );
  };

  return (
    <>
      <Button variant="primary" onClick={() => setOpen(true)}>
        {t("accounts.add.open")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={t("accounts.add.title")} description={t("accounts.add.description")}>
        <form className="flex flex-col gap-4" onSubmit={submit}>
          <TextField
            label={t("accounts.add.name")}
            placeholder={t("accounts.add.namePlaceholder")}
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <SegmentedControl
            label={t("accounts.add.method")}
            value={method}
            onChange={(value) => setMethod(value === "official" ? "official" : "browser")}
            segments={[
              { value: "browser", label: t("accounts.method.browser") },
              { value: "official", label: t("accounts.method.official") },
            ]}
          />
          {add.isError ? <InlineAlert>{add.error.message}</InlineAlert> : null}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button variant="primary" type="submit" loading={add.isPending}>
              {t("accounts.add.submit")}
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
