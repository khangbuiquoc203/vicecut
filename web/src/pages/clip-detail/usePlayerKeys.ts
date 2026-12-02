import { useNavigate } from "@tanstack/react-router";
import { useEffect, type RefObject } from "react";

import { isPlainShortcut } from "@/shared/lib";

const STEP_S = 5;

/** J back 5 s, K play or pause, L forward 5 s (the video editors' keys), N the next clip. */
export function usePlayerKeys(video: RefObject<HTMLVideoElement | null>, next: { clipId: string; search: { tab?: string } } | null) {
  const navigate = useNavigate();
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!isPlainShortcut(event)) return;
      const player = video.current;
      if (event.key === "n" && next) void navigate({ to: "/clips/$clipId", params: { clipId: next.clipId }, search: next.search });
      if (!player) return;
      if (event.key === "k") void (player.paused ? player.play().catch(() => undefined) : player.pause());
      if (event.key === "j") player.currentTime = Math.max(0, player.currentTime - STEP_S);
      if (event.key === "l") player.currentTime = Math.min(player.duration || Infinity, player.currentTime + STEP_S);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [video, next, navigate]);
}
