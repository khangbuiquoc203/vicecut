# HTTP client and the LLM (Ollama / OpenAI-compatible) adapters

Researched 2026-12-04.

## 1. How ViceCut uses it today

**`UrllibHttpClient`** (adapters/http.py:70-152), stdlib `urllib` only:
- Allowlist (:136-146): scheme must be `http`/`https`; host matches exactly or, for entries starting
  with `.`, by suffix (`.tiktokapis.com`). Violation -> `HostNotAllowedError(ExternalServiceError)`.
- `send(HttpRequest)` (:76-102): runs the request in a daemon thread and stops waiting at
  `timeout_s * 2.0` (`DEADLINE_FACTOR`, :20), because the socket timeout alone does not bound a
  server that trickles bytes (an LLM stuck generating). Returns `HttpResponse(status, body, headers)`.
- Errors (:111-117): HTTP error -> `ExternalServiceError("HTTP {code} from {scheme://host}: {body[:500]!r}")`;
  network/timeouts -> `"request to {scheme://host} failed: {exc}"`. `_where` (:149-152) never logs the
  path (Telegram puts the bot token in it).
- `stream_lines` (:119-134): line iterator, UTF-8 with replacement, blank lines skipped, socket
  timeout per read, no overall deadline.
- `HttpRequest.json_post` (:44-53): `Content-Type: application/json; charset=UTF-8`,
  `json.dumps(payload, ensure_ascii=False)` UTF-8. `HttpResponse.json()` (:29-33).
- Behaviours inherited from urllib that are easy to miss: redirects are followed (default
  `HTTPRedirectHandler`) **without re-checking the allowlist**; `HTTP(S)_PROXY` env vars are honoured;
  default `User-Agent: Python-urllib/3.x`; certificates verified with the OS/OpenSSL store.
- Allowlists: `BASE_ALLOWED_HOSTS = {"localhost", "127.0.0.1", ".tiktokapis.com", "api.telegram.org"}`
  (bootstrap/factories/pipeline.py:70) plus the configured LLM host (container.py:105-107,
  pipeline.py:225); probe/pull build a client for the LLM host only (llm/probe.py:18-29, llm/pull.py:18-25).

**Callers**
- LLM chat (adapters/llm/chat.py:29-58): POST `{base_url}/chat/completions` (default
  `http://localhost:11434/v1`, model `qwen2.5:7b-instruct`, chat.py:20-26) with `model, temperature,
  response_format: {"type": "json_object"}, max_tokens (2048), messages[system,user]`, optional
  `Authorization: Bearer`. Reads `choices[0].message.content`, extracts the first `{...}` with a
  DOTALL regex (:53-58), validates with Pydantic, `clamp_score` (:61-65). **No streaming.**
- Users of it: judge.py:144, hook_writer.py:149-201 (two temperatures 0.8/0.2), subtitle_editor.py:68
  (0.1), speech_judge, trimmer, scene.py:107-131 (vision: `image_url` data URLs of JPEG frames,
  temperature 0) and scene.py:94-104 (unload with `keep_alive: 0`).
- Ollama native: `GET /api/tags` (llm/probe.py:52-56, timeout 5 s; health/services.py:50-51);
  `POST /api/pull {"model", "stream": true}` streamed as JSON lines with `status, digest, total,
  completed, error` (llm/pull.py:23-58, timeout 3600 s per read). **The only streaming use.**
- TikTok official API (tiktok/official.py:28, 133-139, 237-257): JSON POSTs to
  `https://open.tiktokapis.com`, chunked `PUT` upload with `Content-Range: bytes a-b/size`, 300 s.
- Telegram / webhook notifier (adapters/notify.py:29, 41-44): JSON POST, 15 s.

## 2. Rust options

| Crate | Version / date | Licence | Notes |
|---|---|---|---|
| `reqwest` | 0.13.5, 2026-09-08 | MIT OR Apache-2.0 | `default-tls` = `rustls` in 0.13 (rustls-platform-verifier: OS trust store); `json`, `stream`, `system-proxy`, `blocking` features |
| `ureq` | (not checked) | | sync, small; would need threads for the deadline |
| `hyper` directly | | | too low-level |

reqwest facts used below (docs.rs `reqwest::redirect::Policy`): default follows up to 10
redirects; `Policy::custom(|attempt| ...)` can inspect `attempt.url()` and `stop()`/`error()`;
`Policy::none()` disables redirects.

## 3. Recommendation

`reqwest` (async, rustls default, features `json`, `stream`) wrapped in an `AllowlistedHttp`
adapter in `vicecut-adapters::http` with the same `HttpClient` / `StreamingHttpClient` ports:
- Host check identical to `_is_allowed` (exact or dot-suffix), done before sending **and** in a
  `redirect::Policy::custom` that re-checks each hop (stricter than today; see open question).
- `send`: `tokio::time::timeout(timeout_s * 2.0, request)` for the hard deadline, plus
  `ClientBuilder::read_timeout(timeout_s)` for the per-wait timeout. No thread needed.
- `stream_lines`: `bytes_stream()` + line splitter, `from_utf8_lossy`, trim, skip blanks, per-chunk
  timeout `timeout_s`.
- Bodies: build JSON with `serde_json::to_vec` (UTF-8, no ASCII escaping, like `ensure_ascii=False`;
  key order follows struct field order, so define request structs in the Python dict order).
- Error text: same `_where` format and `body[:500]` repr-like rendering (Python `bytes!r` style is not
  needed for ADR-003 since log lines may differ, but problem `detail` that reaches the API must match).
- Keep the LLM adapter logic as is: `response_format: json_object`, first-`{...}` regex extraction
  (`regex` crate with `(?s)\{.*\}`), validation with serde + garde, `clamp_score` (first number,
  comma decimal, clamp 0..10).
- One shared `reqwest::Client` per allowlist (connection pooling); a second client with
  `.googlevideo.com` and `www.youtube.com` for YouTube media/chat (see `yt-dlp.md`,
  `chat-downloader.md`).

Parity risk: **low**. Possible differences: redirect handling (if the custom policy blocks a
redirect that urllib followed), proxy env handling (`system-proxy` feature reads OS settings beyond
env vars on Windows/macOS; disable it and use env proxies only to match), User-Agent (set the same
`Python-urllib/3.x`? or a ViceCut UA; servers here do not care), TLS trust store. Detection: record
cases with a local fake LLM/TikTok server that logs the exact request (method, path, headers that
matter, body JSON parsed) and returns canned responses, including a slow-drip response for the
deadline and a redirect to a non-allowed host; compare Rust requests to Python ones after JSON
normalisation.

Fallback: `ureq` with a worker thread per request (mirrors the Python design) if async is unwanted
in an adapter.

Open question: re-check the allowlist on redirects (safer, but a behaviour change from urllib,
which follows redirects anywhere)? Recommended yes; it needs a one-line ADR.
