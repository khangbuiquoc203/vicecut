import { useEffect, useState } from "react";

import type { ClipDetail } from "@/entities/clip";
import { useTranslation } from "@/shared/i18n";
import { Button, Card, InlineAlert } from "@/shared/ui";

import { ClipCopyForm } from "./ClipCopyForm";
import { formatHashtags } from "./hashtags";

const LOCKED = new Set(["published", "publishing"]);

/** "Post copy": what will be published with the clip. `E` opens the editor. */
export function ClipCopyCard({ clip }: { clip: ClipDetail }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const editable = !LOCKED.has(clip.status);

  useEffect(() => {
    if (!editable || editing) return undefined;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target;
      if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) return;
      if (event.key === "e") {
        event.preventDefault();
        setEditing(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [editable, editing]);

  return (
    <Card>
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="font-medium">{t("clip.copyTitle")}</h2>
        {editable && !editing ? (
          <Button size="sm" variant="ghost" aria-keyshortcuts="e" onClick={() => { setSaved(false); setEditing(true); }}>
            {t("common.edit")}
          </Button>
        ) : null}
      </div>
      {editing ? (
        <ClipCopyForm clip={clip} onDone={(ok) => { setEditing(false); setSaved(ok); }} />
      ) : (
        <dl className="flex flex-col gap-4">
          <div>
            <dt className="text-meta font-medium text-text-tertiary">{t("clip.caption")}</dt>
            <dd className="mt-1 whitespace-pre-wrap text-body">{clip.caption || "—"}</dd>
          </div>
          <div>
            <dt className="text-meta font-medium text-text-tertiary">{t("clip.hashtags")}</dt>
            <dd className="mt-1 flex flex-wrap gap-2">
              {formatHashtags(clip.hashtags).split(" ").filter(Boolean).map((tag) => (
                <span key={tag} className="rounded-sm bg-surface-muted px-2 py-0.5 text-meta">{tag}</span>
              ))}
            </dd>
          </div>
          {saved ? <InlineAlert tone="success">{t("clip.copySaved")}</InlineAlert> : null}
        </dl>
      )}
    </Card>
  );
}
