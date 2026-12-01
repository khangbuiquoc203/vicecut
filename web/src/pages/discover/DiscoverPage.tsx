import { ExternalLink } from "lucide-react";

import { channelUrl, SUGGESTED_STATUSES, useChannels } from "@/entities/channel";
import { SuggestionActions } from "@/features/review-suggestion";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, EmptyState, InlineAlert, PageHeader, Skeleton } from "@/shared/ui";

import { FoundVideosSection } from "./FoundVideosSection";
import { HiddenSection } from "./HiddenSection";

/** ADR 0008: new GTA VI videos to scan, then channels the AI found; the user decides. */
export function DiscoverPage() {
  const { t } = useTranslation();
  const suggestions = useChannels(SUGGESTED_STATUSES);
  const rows = suggestions.data ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("discover.title")} subtitle={t("discover.subtitle")} />
      <FoundVideosSection />
      <h2 className="font-serif text-h3 font-medium">{t("discover.channelsTitle")}</h2>
      {suggestions.isError ? (
        <InlineAlert action={<Button onClick={() => void suggestions.refetch()}>{t("common.retry")}</Button>}>
          {t("common.loadError", { detail: suggestions.error.message })}
        </InlineAlert>
      ) : null}
      {suggestions.isPending ? <Skeleton className="h-32" /> : null}
      {!suggestions.isPending && rows.length === 0 && !suggestions.isError ? <EmptyState message={t("discover.empty")} /> : null}
      <ul className="grid gap-4 md:grid-cols-2">
        {rows.map((channel) => (
          <li key={channel.id}>
            <Card className="flex h-full flex-col justify-between gap-4">
              <div>
                <p className="font-medium">{channel.name}</p>
                <a
                  href={channelUrl(channel)}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex items-center gap-1 text-meta text-text-tertiary hover:text-accent-strong"
                >
                  {channel.handle} <ExternalLink aria-hidden size={12} />
                </a>
                {channel.note ? <p className="mt-3 text-body text-text-secondary">{channel.note}</p> : null}
              </div>
              <SuggestionActions channel={channel} />
            </Card>
          </li>
        ))}
      </ul>
      <HiddenSection />
    </div>
  );
}
