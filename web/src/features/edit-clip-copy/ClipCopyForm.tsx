import { useState } from "react";

import type { ClipDetail } from "@/entities/clip";
import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert, TextArea, TextField } from "@/shared/ui";

import { formatHashtags, parseHashtags } from "./hashtags";
import { useEditClipCopy } from "./useEditClipCopy";

export const MAX_CAPTION = 2200;

/** Edit mode of the copy card: caption with a counter, hashtags in one field. */
export function ClipCopyForm({ clip, onDone }: { clip: ClipDetail; onDone: (saved: boolean) => void }) {
  const { t } = useTranslation();
  const edit = useEditClipCopy(clip.id);
  const [caption, setCaption] = useState(clip.caption);
  const [hashtags, setHashtags] = useState(formatHashtags(clip.hashtags));

  const save = () =>
    edit.mutate({ caption, hashtags: parseHashtags(hashtags) }, { onSuccess: () => onDone(true) });

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        save();
      }}
    >
      <TextArea
        label={t("clip.caption")}
        value={caption}
        maxLength={MAX_CAPTION}
        hint={`${caption.length}/${MAX_CAPTION}`}
        onChange={(event) => setCaption(event.target.value)}
        autoFocus
      />
      <TextField
        label={t("clip.hashtags")}
        value={hashtags}
        placeholder={t("clip.hashtagsPlaceholder")}
        onChange={(event) => setHashtags(event.target.value)}
      />
      {edit.isError ? <InlineAlert>{edit.error.message}</InlineAlert> : null}
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={() => onDone(false)}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" loading={edit.isPending}>
          {t("common.save")}
        </Button>
      </div>
    </form>
  );
}
