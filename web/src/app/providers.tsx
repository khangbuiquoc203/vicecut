import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { useEffect, useState, type ReactNode } from "react";

import { authKeys, useAuthSession } from "@/entities/auth";
import { LoginPage } from "@/pages/login";
import { setUnauthorizedHandler } from "@/shared/api";
import { usePrefersDark } from "@/shared/lib";
import { Skeleton, ThemeRoot } from "@/shared/ui";

import { startRealtime } from "./realtime";
import { router } from "./router";

/** Composition root of the SPA: theme, query client, sign-in gate, realtime events, router. */
export function Providers() {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { staleTime: 15_000, retry: 1, refetchOnWindowFocus: true } } }),
  );
  useEffect(() => {
    setUnauthorizedHandler(() => void client.invalidateQueries({ queryKey: authKeys.session }));
    return () => setUnauthorizedHandler(null);
  }, [client]);
  const appearance = usePrefersDark() ? "dark" : "light";
  return (
    <ThemeRoot appearance={appearance}>
      <QueryClientProvider client={client}>
        <AuthGate>
          <Studio />
        </AuthGate>
      </QueryClientProvider>
    </ThemeRoot>
  );
}

/** Password protection is optional: the app shows only once Studio lets this browser in. */
function AuthGate({ children }: { children: ReactNode }) {
  const session = useAuthSession();
  if (session.isPending) return <Skeleton className="m-8 h-40" />;
  if (session.data?.enabled && !session.data.authenticated) return <LoginPage />;
  return children;
}

/** Mounted only when signed in, so the event stream (which cannot sign in) connects afterwards. */
function Studio() {
  const client = useQueryClient();
  useEffect(() => startRealtime(client), [client]);
  return <RouterProvider router={router} />;
}
