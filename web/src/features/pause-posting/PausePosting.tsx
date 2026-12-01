import { useApplySettings, useSettings } from "@/entities/settings";

import { PausePostingView } from "./PausePostingView";

/** Pause or resume posting (the ``publishing.paused`` setting, also under Settings > Publishing). */
export function PausePosting() {
  const settings = useSettings();
  const apply = useApplySettings();
  if (!settings.data) return null;
  const paused = settings.data.values.publishing?.paused === true;
  return (
    <PausePostingView
      paused={paused}
      busy={apply.isPending}
      error={apply.isError ? apply.error.message : ""}
      onToggle={() => apply.mutate({ publishing: { paused: !paused } })}
    />
  );
}
