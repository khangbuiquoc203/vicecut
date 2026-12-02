import { useNavigate, useSearch } from "@tanstack/react-router";

import { CLIP_TABS, ClipCard, ClipTable, clipTab, clipView, isClipTab, useClips, type ClipTab, type ClipView } from "@/entities/clip";
import { ScanVodDialog } from "@/features/scan-vod";
import { useTranslation } from "@/shared/i18n";
import { Button, EmptyState, InlineAlert, PageHeader, SegmentedControl, Skeleton, Tabs } from "@/shared/ui";

const TAB_ORDER: readonly ClipTab[] = ["pending", "scheduled", "published", "rejected", "all"];
const VIEWS: readonly ClipView[] = ["grid", "table"];
const GRID = "grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6";

/** The clip library with status tabs, as stills or as a table. Both live in the URL (``?tab=``,
 * ``?view=table``), so coming back from a clip, or pressing Back, returns to the same list. */
export function ClipsPage() {
  const { t } = useTranslation();
  const search = useSearch({ strict: false });
  const tab = clipTab(search);
  const view = clipView(search);
  const navigate = useNavigate();
  const clips = useClips(CLIP_TABS[tab]);
  const items = clips.data?.pages.flatMap((page) => page.items) ?? [];
  const go = (next: { tab: ClipTab; view: ClipView }) =>
    void navigate({ to: "/clips", search: { ...(next.tab === "pending" ? {} : { tab: next.tab }), ...(next.view === "table" ? { view: "table" } : {}) } });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("clips.title")} actions={<ScanVodDialog />} />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0 flex-1">
          <Tabs
            label={t("clips.title")}
            items={TAB_ORDER.map((value) => ({ value, label: t(`clips.tabs.${value}`) }))}
            value={tab}
            onValueChange={(value) => isClipTab(value) && go({ tab: value, view })}
          />
        </div>
        <SegmentedControl
          label={t("clips.view.label")}
          value={view}
          segments={VIEWS.map((value) => ({ value, label: t(`clips.view.${value}`) }))}
          onChange={(value) => go({ tab, view: value === "table" ? "table" : "grid" })}
        />
      </div>
      {clips.isError ? (
        <InlineAlert action={<Button onClick={() => void clips.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: clips.error.message })}
        </InlineAlert>
      ) : null}
      {clips.isPending ? (
        <div className={GRID}>{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="aspect-[9/16]" />)}</div>
      ) : items.length === 0 && !clips.isError ? (
        <EmptyState message={t("clips.empty")} />
      ) : view === "table" ? (
        <ClipTable clips={items} tab={tab} />
      ) : (
        <div className={GRID}>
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
