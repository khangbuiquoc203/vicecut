import { Fragment } from "react";

import { useTranslation } from "@/shared/i18n";
import { Dialog, Kbd } from "@/shared/ui";

import { NAV_ITEMS } from "./navItems";

interface Row {
  keys: readonly string[];
  label: string;
}

/** Every keyboard shortcut of Studio, opened with "?". */
export function ShortcutsDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { t } = useTranslation();
  const everywhere: Row[] = [
    { keys: ["Ctrl", "K"], label: t("shortcuts.palette") },
    { keys: ["?"], label: t("shortcuts.help") },
    ...NAV_ITEMS.map((item) => ({ keys: ["G", item.shortcut.toUpperCase()], label: t("shortcuts.goTo", { page: t(item.key) }) })),
  ];
  const onClip: Row[] = [
    { keys: ["A"], label: t("shortcuts.approve") },
    { keys: ["R"], label: t("shortcuts.reject") },
    { keys: ["E"], label: t("shortcuts.edit") },
    { keys: ["J"], label: t("shortcuts.back") },
    { keys: ["K"], label: t("shortcuts.playPause") },
    { keys: ["L"], label: t("shortcuts.forward") },
    { keys: ["N"], label: t("shortcuts.next") },
  ];
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("shortcuts.title")} description={t("shortcuts.description")}>
      <div className="flex flex-col gap-5">
        <Table title={t("shortcuts.everywhere")} rows={everywhere} />
        <Table title={t("shortcuts.onClip")} rows={onClip} />
      </div>
    </Dialog>
  );
}

function Table({ title, rows }: { title: string; rows: readonly Row[] }) {
  const { t } = useTranslation();
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-meta font-medium text-text-secondary">{title}</h3>
      <dl className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2 text-body">
        {rows.map((row) => (
          <Fragment key={row.label}>
            <dt className="flex items-center gap-1 whitespace-nowrap">
              {row.keys.map((key, index) => (
                <Fragment key={key}>
                  {index > 0 && row.keys[0] === "G" ? <span className="text-meta text-text-secondary">{t("shortcuts.then")}</span> : null}
                  <Kbd>{key}</Kbd>
                </Fragment>
              ))}
            </dt>
            <dd>{row.label}</dd>
          </Fragment>
        ))}
      </dl>
    </section>
  );
}
