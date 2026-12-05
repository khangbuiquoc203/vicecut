"""Whether an account's credentials are in place on this machine (no network, no secrets read)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from vicecut.domain.accounts import AccountMethod, AccountStatus


class FsAccountReadiness:
    """Browser: the profile folder exists and is not empty. Official: a token was saved."""

    def __init__(self, profiles_dir: Path, has_token: Callable[[str], bool]) -> None:
        self._profiles = profiles_dir
        self._has_token = has_token

    def status(self, name: str, method: AccountMethod) -> AccountStatus:
        ready = (
            self._browser_ready(name) if method is AccountMethod.BROWSER else self._has_token(name)
        )
        return AccountStatus.CONNECTED if ready else AccountStatus.NEEDS_LOGIN

    def _browser_ready(self, name: str) -> bool:
        profile = self._profiles / name
        return profile.is_dir() and any(profile.iterdir())
