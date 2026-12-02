import { fireEvent, render, screen } from "@testing-library/react";
import { useRef } from "react";
import { describe, expect, it, vi } from "vitest";

import { InRouter } from "@/test/routing";

import { usePlayerKeys } from "./usePlayerKeys";

function Player({ next }: { next: string | null }) {
  const video = useRef<HTMLVideoElement>(null);
  usePlayerKeys(video, next ? { clipId: next, search: {} } : null);
  return <video ref={video} data-testid="video" />;
}

describe("usePlayerKeys", () => {
  it("J and L move 5 seconds, K plays and pauses, N opens the next clip", async () => {
    render(
      <InRouter>
        <Player next="c2" />
      </InRouter>,
    );
    const video = await screen.findByTestId<HTMLVideoElement>("video");
    Object.defineProperty(video, "duration", { value: 30 });
    const play = vi.spyOn(video, "play").mockResolvedValue(undefined);
    video.currentTime = 10;
    fireEvent.keyDown(window, { key: "l" });
    expect(video.currentTime).toBe(15);
    fireEvent.keyDown(window, { key: "j" });
    fireEvent.keyDown(window, { key: "j" });
    fireEvent.keyDown(window, { key: "j" });
    expect(video.currentTime).toBe(0);
    fireEvent.keyDown(window, { key: "k" });
    expect(play).toHaveBeenCalled();
    fireEvent.keyDown(window, { key: "l", ctrlKey: true }); // Ctrl+L belongs to the browser
    expect(video.currentTime).toBe(0);
    fireEvent.keyDown(window, { key: "n" });
    expect(await screen.findByText(/^at /)).toBeInTheDocument(); // the router left the clip
    expect(screen.queryByTestId("video")).not.toBeInTheDocument();
  });
});
