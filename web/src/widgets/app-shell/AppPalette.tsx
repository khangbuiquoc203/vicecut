import { useNavigate } from "@tanstack/react-router";
import { Keyboard, Moon, Scissors, Sun } from "lucide-react";
import { useState } from "react";

import { useScanVod } from "@/features/scan-vod";
import { setAppearanceChoice, useAppearance } from "@/shared/lib";
import { useTranslation } from "@/shared/i18n";
import { CommandPalette, type PaletteItem } from "@/shared/ui";

import { NAV_ITEMS } from "./navItems";

const YOUTUBE = /^(https?:\/\/)?(www\.|m\.)?(youtube\.com\/(watch\?v=|live\/|shorts\/)|youtu\.be\/)[\w-]{6,}/;

export interface AppPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onShortcuts: () => void;
}

/** Ctrl/Cmd+K: every page, a pasted YouTube link scanned at once, the theme, the shortcuts. */
export function AppPalette({ open, onOpenChange, onShortcuts }: AppPaletteProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const scan = useScanVod();
  const appearance = useAppearance();
  const [query, setQuery] = useState("");
  const link = query.trim();
  const startScan = () =>
    scan.mutate(
      { url: link, maxClips: null },
      {
        onSuccess: (job) => void navigate({ to: "/jobs", search: { job: job.job_id } }),
        onError: () => onOpenChange(true), // back to the palette, which says why
      },
    );
  const actions: PaletteItem[] = [
    ...(YOUTUBE.test(link) ? [{ key: "scan", label: t("palette.scan"), icon: <Scissors aria-hidden size={16} />, hint: link, keywords: [link], always: true, onSelect: startScan }] : []),
    appearance === "dark"
      ? { key: "light", label: t("palette.toLight"), icon: <Sun aria-hidden size={16} />, onSelect: () => setAppearanceChoice("light") }
      : { key: "dark", label: t("palette.toDark"), icon: <Moon aria-hidden size={16} />, onSelect: () => setAppearanceChoice("dark") },
    { key: "shortcuts", label: t("palette.shortcuts"), icon: <Keyboard aria-hidden size={16} />, hint: "?", onSelect: onShortcuts },
  ];
  const pages: PaletteItem[] = NAV_ITEMS.map(({ to, key, icon: Icon, shortcut }) => ({
    key: to,
    label: t(key),
    icon: <Icon aria-hidden size={16} />,
    hint: `G ${shortcut.toUpperCase()}`,
    onSelect: () => void navigate({ to }),
  }));
  return (
    <CommandPalette
      open={open}
      onOpenChange={(next) => {
        if (next) scan.reset();
        onOpenChange(next);
      }}
      title={t("palette.title")}
      placeholder={t("palette.placeholder")}
      empty={t("palette.empty")}
      query={query}
      onQueryChange={setQuery}
      notice={scan.isError ? t("palette.scanFailed", { detail: scan.error.message }) : undefined}
      groups={[
        { heading: t("palette.actions"), items: actions },
        { heading: t("palette.pages"), items: pages },
      ]}
    />
  );
}
