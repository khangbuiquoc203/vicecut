import { useState } from "react";

import { CLIP_TABS, ClipCard, useClips, type ClipTab } from "@/entities/clip";
import { ScanVodDialog } from "@/features/scan-vod";
import { useTranslation } from "@/shared/i18n";
import { Button, EmptyState, InlineAlert, PageHeader, Skeleton, Tabs } from "@/shared/ui";

const TAB_ORDER: readonly ClipTab[] = ["pending", "scheduled", "published", "rejected", "all"];

function isClipTab(value: string): value is ClipTab {
  return value in CLIP_TABS;
}

/** The clip library with status tabs; "Scan a video" is the page's primary action. */
export function ClipsPage() {
  const { t } = useTranslation();
  const [tab, setTab] = useState<ClipTab>("pending");
  const clips = useClips(CLIP_TABS[tab]);
  const items = clips.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("clips.title")} actions={<ScanVodDialog />} />
      <Tabs
        label={t("clips.title")}
        items={TAB_ORDER.map((value) => ({ value, label: t(`clips.tabs.${value}`) }))}
        value={tab}
        onValueChange={(value) => isClipTab(value) && setTab(value)}
      />
      {clips.isError ? (
        <InlineAlert action={<Button onClick={() => void clips.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: clips.error.message })}
        </InlineAlert>
      ) : null}
      {clips.isPending ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6">
          {Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="aspect-[9/16]" />)}
        </div>
      ) : items.length === 0 && !clips.isError ? (
        <EmptyState message={t("clips.empty")} />
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6">
          {items.map((clip) => (
            <ClipCard key={clip.id} clip={clip} />
          ))}
        </div>
      )}
      {clips.hasNextPage ? (
        <div className="flex justify-center">
          <Button loading={clips.isFetchingNextPage} onClick={() => void clips.fetchNextPage()}>
            {t("clips.loadMore")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
