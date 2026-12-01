import { useState, type FormEvent } from "react";

import { useTranslation } from "@/shared/i18n";
import { Button, Dialog, InlineAlert, TextField } from "@/shared/ui";

import { useAddChannel } from "./useAddChannel";

/** The primary action of the Streamers page. */
export function AddChannelDialog() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [ref, setRef] = useState("");
  const [name, setName] = useState("");
  const add = useAddChannel();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    add.mutate(
      { ref, name },
      {
        onSuccess: () => {
          setRef("");
          setName("");
          setOpen(false);
        },
      },
    );
  };

  return (
    <>
      <Button variant="primary" onClick={() => setOpen(true)}>
        {t("channels.add.open")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title={t("channels.add.title")} description={t("channels.add.description")}>
        <form className="flex flex-col gap-4" onSubmit={submit}>
          <TextField
            label={t("channels.add.ref")}
            placeholder={t("channels.add.refPlaceholder")}
            value={ref}
            onChange={(e) => setRef(e.target.value)}
            required
          />
          <TextField
            label={t("channels.add.name")}
            placeholder={t("channels.add.namePlaceholder")}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          {add.isError ? <InlineAlert>{add.error.message}</InlineAlert> : null}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button variant="primary" type="submit" loading={add.isPending}>
              {t("channels.add.submit")}
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
