"""Publishes through TikTok Studio in a real browser profile you logged into yourself.

This uses your own logged-in session and plain browser automation (no fingerprint spoofing,
no captcha solving). TikTok can change its page at any time — selectors live in config — and
automated posting may violate TikTok's terms and put the account at risk. Keep volumes low.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vicecut.adapters.deps import require
from vicecut.adapters.tiktok.clip_file import require_clip_file
from vicecut.domain.errors import PublishError


@dataclass(frozen=True, slots=True)
class BrowserSelectors:
    upload_url: str = "https://www.tiktok.com/tiktokstudio/upload"
    login_url: str = "https://www.tiktok.com/login"
    file_input: str = 'input[type="file"]'
    caption_editor: str = 'div[contenteditable="true"]'
    post_button: str = 'button[data-e2e="post_video_button"]'
    success_url_glob: str = "**/tiktokstudio/content**"


@dataclass(frozen=True, slots=True)
class BrowserSettings:
    profiles_dir: Path
    headless: bool = False
    locale: str = "vi-VN"
    upload_timeout_s: float = 300.0
    post_timeout_s: float = 120.0
    typing_delay_ms: int = 25
    selectors: BrowserSelectors = field(default_factory=BrowserSelectors)


class PlaywrightTikTokPublisher:
    def __init__(self, settings: BrowserSettings) -> None:
        self._settings = settings

    def publish(self, account: str, video: Path, caption: str) -> str:
        require_clip_file(video)
        sync_api = require("playwright.sync_api", "playwright")
        try:
            with sync_api.sync_playwright() as playwright:
                context = self._open(playwright, account, self._settings.headless)
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    self._upload(page, video, caption)
                finally:
                    context.close()
        except sync_api.Error as exc:
            raise PublishError(f"browser upload failed for {account}: {exc}") from exc
        return f"browser:{account}:{int(time.time())}"

    def login(self, account: str) -> None:
        """Open a visible browser on TikTok's login page; the session is kept in the profile."""
        sync_api = require("playwright.sync_api", "playwright")
        with sync_api.sync_playwright() as playwright:
            context = self._open(playwright, account, headless=False)
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(self._settings.selectors.login_url)
            input(f"Đăng nhập TikTok cho '{account}' trong cửa sổ trình duyệt, xong nhấn Enter… ")
            context.close()

    def _open(self, playwright: Any, account: str, headless: bool) -> Any:
        profile = self._settings.profiles_dir / account
        profile.mkdir(parents=True, exist_ok=True)
        return playwright.chromium.launch_persistent_context(
            str(profile),
            headless=headless,
            locale=self._settings.locale,
            viewport={"width": 1366, "height": 900},
        )

    def _upload(self, page: Any, video: Path, caption: str) -> None:
        selectors = self._settings.selectors
        page.goto(selectors.upload_url, wait_until="domcontentloaded")
        if "login" in page.url:
            raise PublishError("not logged in; run: vicecut tiktok-login <account>")
        page.locator(selectors.file_input).first.set_input_files(str(video))
        self._type_caption(page, caption)
        button = page.locator(selectors.post_button).first
        self._wait_until_enabled(button)
        button.click()
        page.wait_for_url(selectors.success_url_glob, timeout=self._settings.post_timeout_s * 1000)

    def _type_caption(self, page: Any, caption: str) -> None:
        editor = page.locator(self._settings.selectors.caption_editor).first
        editor.wait_for(timeout=self._settings.upload_timeout_s * 1000)
        editor.click()
        page.keyboard.press("ControlOrMeta+A")
        page.keyboard.press("Backspace")
        # Newlines would confirm hashtag suggestions in TikTok's editor; use spaces instead.
        page.keyboard.type(caption.replace("\n", " "), delay=self._settings.typing_delay_ms)
        page.keyboard.press("Escape")

    def _wait_until_enabled(self, button: Any) -> None:
        deadline = time.monotonic() + self._settings.upload_timeout_s
        while time.monotonic() < deadline:
            if button.is_enabled() and button.get_attribute("aria-disabled") != "true":
                return
            time.sleep(2)
        raise PublishError("upload did not finish in time (post button stayed disabled)")
