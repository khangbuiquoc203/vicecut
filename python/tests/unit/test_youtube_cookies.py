"""Optional YouTube cookies: off by default, secret, passed to yt-dlp only when set by the user."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from vicecut.adapters.youtube.cookies import CookieExtractor, SecretCookies
from vicecut.application.use_cases.secrets import SecretService
from vicecut.domain.errors import DomainError, ExternalServiceError
from vicecut.domain.settings_changes import COOKIE_BROWSERS, SecretName, normalise_secret


class MemoryVault:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def names(self) -> frozenset[str]:
        return frozenset(self.values)

    def read(self, name: str) -> str:
        return self.values[name]

    def updated_at(self, name: str) -> Any:
        return None

    def write(self, name: str, value: str) -> None:
        self.values[name] = value

    def delete(self, name: str) -> None:
        del self.values[name]


class Env:
    def __init__(self, values: Mapping[str, str] | None = None) -> None:
        self.values = dict(values or {})

    def get(self, name: str) -> str:
        return self.values.get(name, "")


def make(env: Env | None = None) -> tuple[SecretService, MemoryVault]:
    vault = MemoryVault()
    return SecretService(vault, env or Env(), {}), vault


class TestBrowserValue:
    @pytest.mark.parametrize("browser", COOKIE_BROWSERS)
    def test_accepts_the_supported_browsers_in_any_case(self, browser: str) -> None:
        assert (
            normalise_secret(SecretName.YOUTUBE_COOKIES_BROWSER, f"  {browser.upper()} ") == browser
        )

    @pytest.mark.parametrize("browser", ["", "safari", "chrome:Profile 1", "../x"])
    def test_rejects_anything_else(self, browser: str) -> None:
        with pytest.raises(DomainError, match="browser must be one of"):
            normalise_secret(SecretName.YOUTUBE_COOKIES_BROWSER, browser)

    def test_other_secrets_are_only_trimmed(self) -> None:
        assert normalise_secret(SecretName.LLM_API_KEY, "  sk-x  ") == "sk-x"

    def test_the_service_applies_the_check_when_saving(self) -> None:
        service, _ = make()
        service.put(SecretName.YOUTUBE_COOKIES_BROWSER, "Firefox")
        assert service.value(SecretName.YOUTUBE_COOKIES_BROWSER) == "firefox"
        with pytest.raises(DomainError):
            service.put(SecretName.YOUTUBE_COOKIES_BROWSER, "netscape")


class TestSecretCookies:
    def test_nothing_is_passed_to_yt_dlp_by_default(self) -> None:
        service, _ = make()
        assert SecretCookies(service).options() == {}

    def test_a_cookies_file_becomes_cookiefile(self, tmp_path: Path) -> None:
        jar = tmp_path / "cookies.txt"
        jar.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
        service, _ = make()
        service.put(SecretName.YOUTUBE_COOKIES_FILE, str(jar))
        assert SecretCookies(service).options() == {"cookiefile": str(jar)}

    def test_a_browser_becomes_cookiesfrombrowser(self) -> None:
        service, _ = make()
        service.put(SecretName.YOUTUBE_COOKIES_BROWSER, "edge")
        assert SecretCookies(service).options() == {"cookiesfrombrowser": ("edge",)}

    def test_the_file_wins_when_both_are_set(self, tmp_path: Path) -> None:
        jar = tmp_path / "cookies.txt"
        jar.write_text("x", encoding="utf-8")
        service, _ = make()
        service.put(SecretName.YOUTUBE_COOKIES_FILE, str(jar))
        service.put(SecretName.YOUTUBE_COOKIES_BROWSER, "chrome")
        assert "cookiefile" in SecretCookies(service).options()

    def test_a_missing_file_is_reported_without_repeating_the_path(self, tmp_path: Path) -> None:
        secret_path = str(tmp_path / "secret-folder-name" / "cookies.txt")
        service, _ = make()
        service.put(SecretName.YOUTUBE_COOKIES_FILE, secret_path)
        with pytest.raises(ExternalServiceError) as raised:
            SecretCookies(service).options()
        assert "secret-folder-name" not in str(raised.value)

    def test_an_environment_variable_can_supply_the_value(self) -> None:
        service = SecretService(
            MemoryVault(),
            Env({"YT_BROWSER": "firefox"}),
            {SecretName.YOUTUBE_COOKIES_BROWSER: "YT_BROWSER"},
        )
        assert SecretCookies(service).options() == {"cookiesfrombrowser": ("firefox",)}

    def test_changes_apply_to_the_next_call(self) -> None:
        service, _ = make()
        cookies = SecretCookies(service)
        assert cookies.options() == {}
        service.put(SecretName.YOUTUBE_COOKIES_BROWSER, "chrome")
        assert cookies.options() == {"cookiesfrombrowser": ("chrome",)}
        service.delete(SecretName.YOUTUBE_COOKIES_BROWSER)
        assert cookies.options() == {}


class TestCookieExtractor:
    def test_adds_the_cookies_and_keeps_the_callers_options(self) -> None:
        service, _ = make()
        service.put(SecretName.YOUTUBE_COOKIES_BROWSER, "chrome")
        seen: list[tuple[str, Mapping[str, Any]]] = []

        def inner(url: str, options: Mapping[str, Any]) -> Mapping[str, Any]:
            seen.append((url, options))
            return {"id": "x"}

        extract = CookieExtractor(SecretCookies(service), inner)
        assert extract("https://example/watch", {"format": "best"}) == {"id": "x"}
        assert seen == [
            ("https://example/watch", {"cookiesfrombrowser": ("chrome",), "format": "best"})
        ]

    def test_without_cookies_the_call_is_unchanged(self) -> None:
        service, _ = make()
        seen: list[Mapping[str, Any]] = []

        def inner(url: str, options: Mapping[str, Any]) -> Mapping[str, Any]:
            seen.append(options)
            return {}

        CookieExtractor(SecretCookies(service), inner)("u", {"a": 1})
        assert seen == [{"a": 1}]
