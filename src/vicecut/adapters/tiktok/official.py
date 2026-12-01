"""TikTok Content Posting API publisher (official) + OAuth helpers.

Notes from TikTok's rules that shape this code:
* Until your app passes TikTok's audit, posts are forced to ``SELF_ONLY`` (private) and the
  posting accounts must be private. ``privacy_level`` is therefore validated against the
  options returned by ``creator_info/query`` and falls back to ``SELF_ONLY``.
* ``post_mode="inbox"`` sends the video to the creator's TikTok inbox as a draft instead.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from vicecut.adapters.http import HttpClient, HttpRequest
from vicecut.adapters.tiktok.clip_file import require_clip_file
from vicecut.application.ports import Clock
from vicecut.domain.errors import PublishError

API = "https://open.tiktokapis.com"
AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
SINGLE_CHUNK_LIMIT = 64 * 1024 * 1024
CHUNK_SIZE = 10 * 1024 * 1024
DONE_STATUSES = {"PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"}


@dataclass(frozen=True, slots=True)
class TikTokAppSettings:
    client_key: str
    client_secret: str
    redirect_uri: str
    scopes: tuple[str, ...] = ("user.info.basic", "video.publish", "video.upload")
    post_mode: str = "direct"  # "direct" or "inbox"
    privacy_level: str = "PUBLIC_TO_EVERYONE"
    status_timeout_s: float = 600.0
    poll_interval_s: float = 5.0


@dataclass(frozen=True, slots=True)
class OAuthTokens:
    access_token: str
    refresh_token: str
    expires_at: float
    open_id: str

    def expired(self, now: float, margin_s: float = 300) -> bool:
        return now >= self.expires_at - margin_s


class TokenStore:
    """One JSON file per account, readable only by the owner (chmod 600)."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def load(self, account: str) -> OAuthTokens | None:
        path = self._path(account)
        if not path.exists():
            return None
        return OAuthTokens(**json.loads(path.read_text(encoding="utf-8")))

    def save(self, account: str, tokens: OAuthTokens) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        path = self._path(account)
        path.write_text(json.dumps(asdict(tokens)), encoding="utf-8")
        path.chmod(0o600)

    def _path(self, account: str) -> Path:
        safe = "".join(ch for ch in account if ch.isalnum() or ch in "-_.")
        return self._directory / f"{safe}.json"


@dataclass(frozen=True, slots=True)
class PkcePair:
    verifier: str
    challenge: str

    @staticmethod
    def generate() -> PkcePair:
        verifier = secrets.token_urlsafe(64)[:96]
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return PkcePair(verifier, challenge)


class TikTokOAuth:
    def __init__(self, http: HttpClient, settings: TikTokAppSettings, clock: Clock) -> None:
        self._http = http
        self._settings = settings
        self._clock = clock

    def authorize_url(self, state: str, pkce: PkcePair) -> str:
        query = {
            "client_key": self._settings.client_key,
            "scope": ",".join(self._settings.scopes),
            "response_type": "code",
            "redirect_uri": self._settings.redirect_uri,
            "state": state,
            "code_challenge": pkce.challenge,
            "code_challenge_method": "S256",
        }
        return f"{AUTHORIZE_URL}?{urlencode(query)}"

    def exchange_code(self, code: str, pkce: PkcePair) -> OAuthTokens:
        return self._token_request(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._settings.redirect_uri,
                "code_verifier": pkce.verifier,
            }
        )

    def refresh(self, tokens: OAuthTokens) -> OAuthTokens:
        return self._token_request(
            {"grant_type": "refresh_token", "refresh_token": tokens.refresh_token}
        )

    def _token_request(self, fields: Mapping[str, str]) -> OAuthTokens:
        form = {
            "client_key": self._settings.client_key,
            "client_secret": self._settings.client_secret,
            **fields,
        }
        request = HttpRequest(
            "POST",
            f"{API}/v2/oauth/token/",
            {"Content-Type": "application/x-www-form-urlencoded"},
            urlencode(form).encode(),
        )
        data = self._http.send(request).json()
        if "access_token" not in data:
            raise PublishError(f"TikTok token request failed: {data}")
        return OAuthTokens(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_at=self._clock.now().timestamp() + float(data["expires_in"]),
            open_id=data.get("open_id", ""),
        )


def plan_chunks(size: int) -> list[tuple[int, int]]:
    """Byte ranges (inclusive) per TikTok's chunk rules; the last chunk absorbs the remainder."""
    if size <= 0:
        raise PublishError("video file is empty")
    if size <= SINGLE_CHUNK_LIMIT:
        return [(0, size - 1)]
    count = size // CHUNK_SIZE
    ranges = [(i * CHUNK_SIZE, (i + 1) * CHUNK_SIZE - 1) for i in range(count - 1)]
    ranges.append(((count - 1) * CHUNK_SIZE, size - 1))
    return ranges


class TikTokOfficialPublisher:
    def __init__(
        self,
        http: HttpClient,
        oauth: TikTokOAuth,
        tokens: TokenStore,
        settings: TikTokAppSettings,
        clock: Clock,
    ) -> None:
        self._http = http
        self._oauth = oauth
        self._tokens = tokens
        self._settings = settings
        self._clock = clock

    def publish(self, account: str, video: Path, caption: str) -> str:
        require_clip_file(video)
        token = self._valid_token(account)
        chunks = plan_chunks(video.stat().st_size)
        publish_id, upload_url = self._init(token, video.stat().st_size, chunks, caption)
        self._upload(upload_url, video, chunks)
        self._wait_until_done(token, publish_id)
        return f"tiktok:{publish_id}"

    def _valid_token(self, account: str) -> str:
        tokens = self._tokens.load(account)
        if tokens is None:
            raise PublishError(f"no TikTok token for {account}; run: vicecut tiktok-auth {account}")
        if tokens.expired(self._clock.now().timestamp()):
            tokens = self._oauth.refresh(tokens)
            self._tokens.save(account, tokens)
        return tokens.access_token

    def _init(
        self, token: str, size: int, chunks: list[tuple[int, int]], caption: str
    ) -> tuple[str, str]:
        source = {
            "source": "FILE_UPLOAD",
            "video_size": size,
            "chunk_size": chunks[0][1] + 1,
            "total_chunk_count": len(chunks),
        }
        if self._settings.post_mode == "inbox":
            data = self._api(token, "/v2/post/publish/inbox/video/init/", {"source_info": source})
        else:
            post_info = {
                "title": caption,
                "privacy_level": self._privacy(token),
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
            }
            data = self._api(
                token,
                "/v2/post/publish/video/init/",
                {"post_info": post_info, "source_info": source},
            )
        return str(data["publish_id"]), str(data["upload_url"])

    def _privacy(self, token: str) -> str:
        options = self._api(token, "/v2/post/publish/creator_info/query/", {}).get(
            "privacy_level_options", []
        )
        wanted = self._settings.privacy_level
        return wanted if wanted in options else "SELF_ONLY"

    def _upload(self, upload_url: str, video: Path, chunks: list[tuple[int, int]]) -> None:
        size = video.stat().st_size
        with video.open("rb") as handle:
            for start, end in chunks:
                handle.seek(start)
                body = handle.read(end - start + 1)
                headers = {
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(body)),
                    "Content-Range": f"bytes {start}-{end}/{size}",
                }
                self._http.send(HttpRequest("PUT", upload_url, headers, body, 300.0))

    def _wait_until_done(self, token: str, publish_id: str) -> None:
        deadline = time.monotonic() + self._settings.status_timeout_s
        while time.monotonic() < deadline:
            data = self._api(token, "/v2/post/publish/status/fetch/", {"publish_id": publish_id})
            status = data.get("status")
            if status in DONE_STATUSES:
                return
            if status == "FAILED":
                raise PublishError(f"TikTok rejected the post: {data.get('fail_reason')}")
            time.sleep(self._settings.poll_interval_s)
        raise PublishError(f"TikTok processing timed out for {publish_id}")

    def _api(self, token: str, path: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        request = HttpRequest.json_post(
            f"{API}{path}", payload, {"Authorization": f"Bearer {token}"}
        )
        body = self._http.send(request).json()
        error = body.get("error") or {}
        if error.get("code") not in (None, "ok"):
            raise PublishError(f"TikTok API {path}: {error.get('code')} {error.get('message')}")
        data: dict[str, Any] = body.get("data") or {}
        return data
