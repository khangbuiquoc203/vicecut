import { useTranslation } from "@/shared/i18n";
import { Button, InlineAlert } from "@/shared/ui";

interface PausePostingViewProps {
  paused: boolean;
  busy: boolean;
  error: string;
  onToggle: () => void;
}

/** The switch that holds every post back, and the notice while it does. */
export function PausePostingView({ paused, busy, error, onToggle }: PausePostingViewProps) {
  const { t } = useTranslation();
  const button = (
    <Button variant={paused ? "primary" : "secondary"} loading={busy} onClick={onToggle}>
      {paused ? t("queue.pause.resume") : t("queue.pause.pause")}
    </Button>
  );
  return (
    <div className="flex flex-col gap-3">
      {paused ? (
        <InlineAlert tone="warning" action={button}>
          {t("queue.pause.notice")}
        </InlineAlert>
      ) : (
        <div className="flex justify-end">{button}</div>
      )}
      {error ? <InlineAlert>{error}</InlineAlert> : null}
    </div>
  );
}
