import { describe, expect, it } from "vitest";

import { channelStatusTone, channelUrl } from "./status";

describe("channel status", () => {
  it("highlights paused and blocked channels", () => {
    expect(channelStatusTone("following")).toBe("success");
    expect(channelStatusTone("paused")).toBe("warning");
    expect(channelStatusTone("blocked")).toBe("danger");
    expect(channelStatusTone("suggested")).toBe("neutral");
  });

  it("links to the channel by id or handle", () => {
    expect(channelUrl({ channel_id: "UC123", handle: "UC123" })).toBe("https://www.youtube.com/channel/UC123");
    expect(channelUrl({ channel_id: "@meo", handle: "@meo" })).toBe("https://www.youtube.com/@meo");
  });
});
