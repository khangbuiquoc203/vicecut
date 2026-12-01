import { Outlet, useNavigate, useRouterState } from "@tanstack/react-router";
import { useEffect } from "react";

import { useSetup } from "@/entities/setup";
import { useSystemInfo } from "@/entities/system";
import { EngineToggle } from "@/features/engine-toggle";
import { SignOutButton } from "@/features/sign-in";
import { useConnected } from "@/shared/api";
import { useTranslation } from "@/shared/i18n";
import { Badge } from "@/shared/ui";

import { RunningJobsToast } from "./RunningJobsToast";
import { Sidebar } from "./Sidebar";

export function AppShell() {
  const { t } = useTranslation();
  const connected = useConnected();
  const info = useSystemInfo();
  const setup = useSetup();
  const navigate = useNavigate();
  const path = useRouterState({ select: (state) => state.location.pathname });
  const needsSetup = setup.data?.completed === false;

  // A new installation starts in the setup wizard (it can be skipped from there).
  useEffect(() => {
    if (needsSetup && path !== "/setup") void navigate({ to: "/setup" });
  }, [needsSetup, path, navigate]);
  return (
    <div className="flex min-h-screen bg-bg">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4">
        {t("app.skipToContent")}
      </a>
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-4 border-b border-border px-6 py-3">
          <div className="flex items-center gap-3">
            {info.data?.demo ? <Badge tone="accent">{t("app.demoBadge")}</Badge> : null}
          </div>
          <div className="flex items-center gap-3">
            <EngineToggle />
            <SignOutButton />
          </div>
        </header>
        {connected ? null : (
          <p role="status" className="border-b border-border bg-surface-muted px-6 py-1.5 text-meta text-warning">
            {t("connection.lost")}
          </p>
        )}
        <main id="main" className="mx-auto w-full max-w-content flex-1 px-6 py-8 max-md:pb-24">
          <Outlet />
        </main>
        <RunningJobsToast />
        <footer className="px-6 pb-4 text-meta text-text-tertiary max-md:pb-24">
          {t("app.version", { version: info.data?.version ?? "" })}
        </footer>
      </div>
    </div>
  );
}
