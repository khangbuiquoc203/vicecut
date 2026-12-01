import { useBlocker } from "@tanstack/react-router";
import { useEffect } from "react";

import { useTranslation } from "@/shared/i18n";
import { Button, Dialog } from "@/shared/ui";

import type { SettingsDraft } from "./useSettingsDraft";

/** Asks before leaving Settings with unsaved changes (in-app and tab close); Ctrl/Cmd+S saves. */
export function LeaveGuard({ form }: { form: SettingsDraft }) {
  const { t } = useTranslation();
  const dirty = form.dirtyCount > 0;
  const blocker = useBlocker({
    shouldBlockFn: ({ next }) => dirty && !next.pathname.startsWith("/settings"),
    enableBeforeUnload: () => dirty,
    withResolver: true,
  });

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (dirty && form.restartPaths.length === 0) form.save();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dirty, form]);

  return (
    <Dialog open={blocker.status === "blocked"} onOpenChange={() => blocker.reset?.()} title={t("settings.leave.title")} description={t("settings.leave.description", { count: form.dirtyCount })}>
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={() => blocker.reset?.()}>
          {t("settings.leave.stay")}
        </Button>
        <Button variant="danger" onClick={() => blocker.proceed?.()}>
          {t("settings.leave.discard")}
        </Button>
      </div>
    </Dialog>
  );
}
