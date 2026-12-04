# chat-downloader (YouTube live chat)

Researched 2026-12-04. Installed: chat-downloader 0.2.8 (PyPI, MIT). Last release 0.2.8 on
2023-09-03 (PyPI JSON): over three years without a release.

## 1. How ViceCut uses it today

Correction to the task brief: **past-VOD chat replay does not use chat-downloader.** It uses yt-dlp's
`live_chat` subtitle (youtube/chat.py:91-125, see `yt-dlp.md`). chat-downloader is used only for the
**live** chat of an ongoing broadcast:

- `ChatDownloaderLiveChat.messages(stream, stop)` (youtube/chat.py:128-147):
  `chat_downloader.ChatDownloader().get_chat(stream.url, message_groups=["messages", "superchat"],
  inactivity_timeout=180.0)`; iterates until `stop` is set; any exception -> `ExternalServiceError`.
- Mapping (chat.py:150-156): `t = item["timestamp"] / 1_000_000` (Unix epoch seconds, from YouTube's
  `timestampUsec`), `author = item["author"]["name"]`, `text = item["message"]`,
  `is_paid = message_type in {"paid_message", "paid_sticker"}`.
- Groups (chat_downloader/sites/youtube.py:458-472): `messages` = `text_message`; `superchat` =
  `membership_item`, `paid_message`, `paid_sticker`, `sponsorships_gift_purchase_announcement`.
- Wired once: `Container.live_session` (bootstrap/container.py:231).
- Replay parsing that already exists in ViceCut (chat.py:24-64) reads the same YouTube renderers:
  `liveChatTextMessageRenderer`, `liveChatPaidMessageRenderer`, `liveChatPaidStickerRenderer`,
  `authorName.simpleText`, `message.runs[].text | emoji.shortcuts[0]`.

## 2. Rust options

| Crate | Version / date | Licence | Notes |
|---|---|---|---|
| `brainrot` (pykeio) | 0.3.0, 2026-02-22 | Apache-2.0 | "Live chat interface for Twitch & YouTube"; README: YouTube "Supports VODs", "No authentication required". Small (14 stars). |
| `youtube_chat` (lemolatoon) | 0.2.2, 2024-12-16 | MIT | "fetch chat comments of youtube live"; port of the JS youtube-chat; two years idle. |
| `innertube-rs` | 0.12.0, 2026-11-12 | (not checked) | general InnerTube client port; chat not confirmed. |

None is a drop-in for the exact message groups and fields above; each would need a mapping layer and
carries its own breakage risk when YouTube changes.

## 3. Protocol (from primary sources: yt-dlp `downloader/youtube_live_chat.py` 2026.11.23 and
chat-downloader `sites/youtube.py` 0.2.8)

1. GET the watch page `https://www.youtube.com/watch?v=<id>`; extract `ytInitialData` and `ytcfg`.
   Initial continuation: `contents.twoColumnWatchNextResults.conversationBar.liveChatRenderer
   .continuations[0].reloadContinuationData.continuation` (youtube_live_chat.py:145-147).
   From `ytcfg`: `INNERTUBE_API_KEY`, `INNERTUBE_CONTEXT` (with `client.visitorData`),
   `INNERTUBE_CONTEXT_CLIENT_NAME`, `INNERTUBE_CLIENT_VERSION` (:151-158; chat_downloader :1641-1660).
2. First page: GET `https://www.youtube.com/live_chat?continuation=<c>` (replay:
   `live_chat_replay?continuation=`), parse its initial data (:162-165, :186-187).
3. Loop: POST `https://www.youtube.com/youtubei/v1/live_chat/get_live_chat?key=<key>` (replay:
   `get_live_chat_replay`) with JSON `{"context": INNERTUBE_CONTEXT, "continuation": c}`; replay adds
   `currentPlayerState.playerOffsetMs = max(offset - 5000, 0)`; `clickTracking.clickTrackingParams`
   when given; headers `content-type: application/json`, `x-youtube-client-name`,
   `x-youtube-client-version`, visitor data (:169-185).
4. Response: `continuationContents.liveChatContinuation` with `actions[]` (`addChatItemAction.item`)
   and `continuations[0]`: live uses `invalidationContinuationData` or `timedContinuationData`
   (`continuation`, `timeoutMs`) (:95-103); replay uses `liveChatReplayContinuationData` (:54-59).
5. Live polling waits `timeoutMs`, clamped to 0..8000 ms by chat-downloader (youtube.py:2008-2030).
   The stream is over when no continuation is returned; chat-downloader also stops after
   `inactivity_timeout` seconds without messages.

No login, captcha or fingerprint handling is involved: these are the same public requests a browser
makes for a logged-out viewer. Cookies are not sent by ViceCut for live chat today.

## 4. Recommendation

Reimplement the live-chat loop natively (~200 lines) in `vicecut-adapters::youtube::chat` with the
allowlisted reqwest client (`www.youtube.com` only), reusing the renderer parser already needed for
replay files (one parser for both, as the renderers are the same). Fake HTTP in unit tests with
recorded `get_live_chat` responses. Keep the 180 s inactivity rule and the `stop` flag; take
`timestamp` from `timestampUsec` (microseconds) to keep `t` identical.

Parity risk: **medium**. Differences that could appear: message types chat-downloader classifies
differently (membership and gift items are in its `superchat` group but are `is_paid = False` in
ViceCut, so they still count as messages with whatever `message` text chat-downloader builds);
emoji text (chat-downloader's `message` vs our `runs` join); polling cadence (affects only timing).
Detection: record raw `get_live_chat` responses from a live session alongside the Python
`ChatMessage` stream, then feed the same responses to the Rust parser and compare messages exactly.

Fallback: `yt-dlp --skip-download --write-subs --sub-langs live_chat` also follows a **live** chat
(protocol `youtube_live_chat`, youtube_live_chat.py:163-165), writing JSON lines we already parse;
run as a subprocess with a timeout and kill on `stop`. A Python sidecar running chat-downloader is the
last resort.

Open question: should membership/gift items keep counting as chat messages (as now), given that a
native parser must decide their text explicitly?
