"""TikTok accounts Studio posts to. Credentials never live here (browser profile / token files)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from vicecut.domain.errors import DomainError

MAX_NAME_LENGTH = 40
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-]*")


class AccountMethod(StrEnum):
    BROWSER = "browser"  # a logged-in Chromium profile
    OFFICIAL = "official"  # TikTok Content Posting API (OAuth token)


class AccountStatus(StrEnum):
    CONNECTED = "connected"
    NEEDS_LOGIN = "needs_login"


def validate_account_name(name: str) -> str:
    """The name doubles as a folder/file name, so it is restricted to a safe alphabet."""
    cleaned = name.strip()
    if not cleaned or len(cleaned) > MAX_NAME_LENGTH or not _NAME.fullmatch(cleaned):
        raise DomainError(
            f"account name must be 1-{MAX_NAME_LENGTH} letters, digits, '.', '_' or '-' "
            "and start with a letter or digit"
        )
    return cleaned


@dataclass(frozen=True, slots=True)
class Account:
    id: str
    name: str
    method: AccountMethod
    status: AccountStatus
    created_at: datetime

    def __post_init__(self) -> None:
        validate_account_name(self.name)
        if self.created_at.tzinfo is None:
            raise DomainError("created_at must be timezone-aware")

    def with_status(self, status: AccountStatus) -> Account:
        return Account(self.id, self.name, self.method, status, self.created_at)
