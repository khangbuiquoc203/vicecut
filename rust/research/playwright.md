# Playwright (TikTok browser publishing)

Researched 2026-12-04. Installed: playwright 1.65.2 (Python, sync API), Playwright's own Chromium.

## 1. How ViceCut uses it today

Only for the **browser publisher** to TikTok Studio, plus a login helper and a health check. The
official TikTok API publisher (tiktok/official.py) and `dry_run` do not use a browser.

- `PlaywrightTikTokPublisher` (adapters/tiktok/browser.py:41-108), built in
  bootstrap/factories/publishing.py:47-57 from `[tiktok_browser]` config (headless default `false`,
  bootstrap/config.py:167; `selectors` overrides :171).
- Launch (browser.py:70-78): `playwright.chromium.launch_persistent_context(profiles_dir/<account>,
  headless=..., locale="vi-VN", viewport={"width": 1366, "height": 900})`. One persistent Chromium
  profile per account; the profile directory is what `FsAccountReadiness` checks
  (tiktok/readiness.py:11-25) and what CLAUDE.md forbids committing.
- Upload (browser.py:80-90): `page.goto(upload_url, wait_until="domcontentloaded")`; if `"login" in
  page.url` -> `PublishError`; `page.locator('input[type="file"]').first.set_input_files(video)`;
  caption; wait until the post button is enabled (polls `is_enabled()` and
  `get_attribute("aria-disabled") != "true"` every 2 s up to 300 s, :102-108); `click()`;
  `page.wait_for_url("**/tiktokstudio/content**", timeout=120 s)`.
- Caption (browser.py:92-100): `locator('div[contenteditable="true"]').first.wait_for(300 s)`,
  `click()`, `keyboard.press("ControlOrMeta+A")`, `press("Backspace")`,
  `keyboard.type(caption with "\n" -> " ", delay=25 ms)`, `press("Escape")`.
- Login (browser.py:60-68): headed browser on `https://www.tiktok.com/login`, waits for Enter on the
  terminal (`input(...)`, Vietnamese prompt), closes. The user logs in by hand.
- Errors: `playwright.sync_api.Error` -> `PublishError` (:56-57). Return id
  `browser:<account>:<unix time>` (:58).
- Health: `chromium_installed()` checks `playwright.chromium.executable_path` exists
  (adapters/media/models.py:32-39; `ChromiumCheck`, adapters/health/services.py:171-174, hint
  "playwright install chromium").
- Safety stance (browser.py:1-6, CLAUDE.md): own logged-in session, plain automation, **no
  fingerprint spoofing, no captcha solving**. The port must keep this: no stealth plugins, no
  user-agent or `navigator.webdriver` patching.

## 2. Rust options

| Crate | Version / date | Licence | Protocol | Status |
|---|---|---|---|---|
| `chromiumoxide` (mattsse) | 0.9.1, 2026-02-25 | MIT OR Apache-2.0 | CDP, async (tokio) | maintained |
| `headless_chrome` | 1.0.22, 2026-06-11 | MIT | CDP, sync | maintained |
| `fantoccini` (jonhoo) | 0.22.2, 2026-11-15 | MIT OR Apache-2.0 | WebDriver (needs chromedriver) | maintained |
| `playwright` (octaltree/playwright-rust) | 0.0.20, 2022-08-20 | MIT OR Apache-2.0 | drives the Node Playwright driver | **unmaintained** (4 years) |

**chromiumoxide** covers everything used (docs.rs 0.9.1):
- `BrowserConfig::builder().user_data_dir(p).with_head()/headless_mode(..).window_size(1366, 900)
  .viewport(..).chrome_executable(p).arg("--lang=vi-VN").launch_timeout(..).request_timeout(..)`.
- `Page::goto`, `Page::url`, `Page::find_element(css)`, `Page::wait_for_navigation`,
  `Page::evaluate`, `Page::execute(<raw CDP command>)`.
- `Element::click`, `type_str`, `press_key`, `attribute`, `focus`.
- File input: no helper, but the CDP command `DOM.setFileInputFiles` is generated as
  `chromiumoxide::cdp::browser_protocol::dom::SetFileInputFilesParams { files, node_id,
  backend_node_id, object_id }`, sent with `page.execute`.
- Missing vs Playwright: auto-waiting locators (`.first.wait_for`, `is_enabled`), `wait_for_url`
  with a glob, `keyboard.type(delay=)`, `ControlOrMeta` chord, `locale` emulation, and a managed
  browser download (`fetcher` feature exists but downloads from the network). Each is a few lines:
  poll `find_element` with a deadline, read `disabled`/`aria-disabled`, poll `page.url()` against a
  glob, type char by char with `Input.dispatchKeyEvent` and a 25 ms sleep.
- Builds on all four targets (pure Rust, needs a Chrome/Chromium binary at run time).

**headless_chrome**: sync API, similar coverage; fewer CDP conveniences; would block a tokio thread.
**fantoccini**: needs a chromedriver of the matching version as another process: one more binary
to install and keep in step with Chrome.

## 3. Recommendation

`chromiumoxide` with a small `TikTokStudio` page driver in `vicecut-adapters::tiktok::browser` that
reimplements the six Playwright behaviours above (wait-for-selector, enabled check, URL glob wait,
typed text with delay, select-all + backspace, set files). Selectors stay in config unchanged.
Browser binary: look for an installed Chrome/Chromium (config path, then PATH, then Playwright's
existing `ms-playwright` cache so current users need nothing new). The health check becomes "a
Chromium binary is found".

Profile compatibility (ADR-004): `launch_persistent_context(dir)` is a plain Chromium
`--user-data-dir`, so chromiumoxide can open the same folder and keep the login, provided the
Chromium used is the same major version or newer (Chromium upgrades profiles forward, not back).

Parity risk: **medium** (behavioural, not data). TikTok's page is outside our control; timing of
auto-waits differs; typing events differ slightly. Detection: E2E cannot hit TikTok (CLAUDE.md); use
a local fixture page that mimics the upload form (file input, contenteditable, a button enabled after
upload, redirect to `/tiktokstudio/content`) served by the test, run both publishers against it and
compare the captured form state (file name, caption text, click order).

Fallback: keep `playwright` behind a Python sidecar (`vicecut-publish-browser` run as a subprocess
with an argument list and timeout), or the official API publisher, which already exists.

Open questions: (1) Is reusing Playwright's downloaded Chromium acceptable, or should users point to
a system Chrome? (2) Keep `tiktok-login` waiting on Enter in the terminal (CLI parity) — yes by
ADR-003 stdout rule, unless the owner wants a UI flow.
