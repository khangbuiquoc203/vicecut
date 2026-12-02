import { Outlet, useNavigate, useRouterState } from "@tanstack/react-router";
import { Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { useSetup } from "@/entities/setup";
import { useSystemInfo } from "@/entities/system";
import { EngineToggle } from "@/features/engine-toggle";
import { SignOutButton } from "@/features/sign-in";
import { useConnected } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Badge, Button, Kbd } from "@/shared/ui";

import { AppearanceMenu } from "./AppearanceMenu";
import { AppPalette } from "./AppPalette";
import { MobileNav } from "./MobileNav";
import { navItemFor } from "./navItems";
import { RunningJobsToast } from "./RunningJobsToast";
import { ShortcutsDialog } from "./ShortcutsDialog";
import { Sidebar } from "./Sidebar";
import { useGlobalShortcuts } from "./useGlobalShortcuts";

export function AppShell() {
  const { t } = useTranslation();
  const connected = useConnected();
  const info = useSystemInfo();
  const path = useRouterState({ select: (state) => state.location.pathname });
  const [palette, setPalette] = useState(false);
  const [help, setHelp] = useState(false);
  useGlobalShortcuts({ onPalette: useCallback(() => setPalette(true), []), onHelp: useCallback(() => setHelp(true), []) });
  useSetupRedirect(path);
  useWindowTitle(path);
  return (
    <div className="flex min-h-screen bg-bg">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4">
        {t("app.skipToContent")}
      </a>
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-border px-6 py-3 max-md:px-4">
          <div className="flex items-center gap-3">
            {info.data?.demo ? <Badge tone="accent">{t("app.demoBadge")}</Badge> : null}
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="ghost" onClick={() => setPalette(true)} aria-label={t("palette.open")} aria-keyshortcuts="Control+K Meta+K">
              <Search aria-hidden size={16} />
              <span className="max-sm:hidden">{t("palette.open")}</span>
              <span className="max-md:hidden">
                <Kbd>Ctrl K</Kbd>
              </span>
            </Button>
            <AppearanceMenu />
            <EngineToggle />
            <SignOutButton />
          </div>
        </header>
        {connected ? null : (
          <p role="status" className="border-b border-border bg-surface-muted px-6 py-1.5 text-meta text-warning">
            {t("connection.lost")}
          </p>
        )}
        <main id="main" className="mx-auto w-full max-w-content flex-1 px-6 py-8 max-md:px-4 max-md:pb-24">
          <Outlet />
        </main>
        <RunningJobsToast />
        <footer className="px-6 pb-4 text-meta text-text-tertiary max-md:pb-24">{t("app.version", { version: info.data?.version ?? "" })}</footer>
      </div>
      <MobileNav />
      <AppPalette open={palette} onOpenChange={setPalette} onShortcuts={() => setHelp(true)} />
      <ShortcutsDialog open={help} onOpenChange={setHelp} />
    </div>
  );
}

/** A new installation starts in the setup wizard (it can be skipped from there). */
function useSetupRedirect(path: string) {
  const setup = useSetup();
  const navigate = useNavigate();
  const needsSetup = setup.data?.completed === false;
  useEffect(() => {
    if (needsSetup && path !== "/setup") void navigate({ to: "/setup" });
  }, [needsSetup, path, navigate]);
}

/** "Clips · ViceCut": the page in the browser tab and the history list. */
function useWindowTitle(path: string) {
  const { t } = useTranslation();
  useEffect(() => {
    const item = navItemFor(path);
    document.title = item ? `${t(item.key)} · ${t("app.name")}` : t("app.name");
  }, [path, t]);
}
