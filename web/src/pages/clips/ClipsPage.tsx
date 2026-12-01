import { useNavigate, useSearch } from "@tanstack/react-router";

import { CLIP_TABS, ClipCard, clipTab, isClipTab, useClips, type ClipTab } from "@/entities/clip";
import { ScanVodDialog } from "@/features/scan-vod";
import { useTranslation } from "@/shared/i18n";
import { Button, EmptyState, InlineAlert, PageHeader, Skeleton, Tabs } from "@/shared/ui";

const TAB_ORDER: readonly ClipTab[] = ["pending", "scheduled", "published", "rejected", "all"];

/** The clip library with status tabs; the tab lives in the URL (``?tab=``), so coming back from
 * a clip, or pressing Back, returns to it. "Scan a video" is the page's primary action. */
export function ClipsPage() {
  const { t } = useTranslation();
  const tab = clipTab(useSearch({ strict: false }));
  const navigate = useNavigate();
  const clips = useClips(CLIP_TABS[tab]);
  const items = clips.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("clips.title")} actions={<ScanVodDialog />} />
      <Tabs
        label={t("clips.title")}
        items={TAB_ORDER.map((value) => ({ value, label: t(`clips.tabs.${value}`) }))}
        value={tab}
        onValueChange={(value) => {
          if (isClipTab(value)) void navigate({ to: "/clips", search: value === "pending" ? {} : { tab: value } });
        }}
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
            <ClipCard key={clip.id} clip={clip} tab={tab} />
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
