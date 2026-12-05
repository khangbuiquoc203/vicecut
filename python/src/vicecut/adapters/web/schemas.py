"""API schemas (Pydantic) — the source of the OpenAPI contract (ADR-0010). Kept separate from
domain types; ``mappers.py`` converts between them."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from vicecut.application.job_requests import JobStarted


class EngineOut(BaseModel):
    state: str
    detail: str = ""


class DashboardOut(BaseModel):
    moments_24h: int
    clips_total: int
    pending_review: int
    scheduled: int
    published: int
    failed_publications: int
    rejected: int
    engine: EngineOut


class ClipOut(BaseModel):
    id: str
    hook: str
    channel_name: str
    status: str
    viral_score: int
    duration_s: float
    layout: str
    created_at: datetime | None
    media_url: str | None
    thumbnail_url: str | None = Field(description="A small JPEG still; null without a video")


class ClipPage(BaseModel):
    items: list[ClipOut]
    next_cursor: str | None


class ClipDetailOut(ClipOut):
    caption: str
    hashtags: list[str]
    category: str
    reason: str
    video_id: str
    chat_score: float | None
    window_start_s: float | None
    window_end_s: float | None


class ClipStatusOut(BaseModel):
    id: str
    status: str


class PublicationStatusOut(BaseModel):
    id: str
    status: str


class PublicationOut(BaseModel):
    id: str
    clip_id: str
    account: str
    status: str
    caption: str
    created_at: datetime
    published_at: datetime | None
    remote_ref: str | None
    error: str | None


class StageOut(BaseModel):
    key: str
    status: Literal["pending", "running", "done", "skipped", "failed"]
    weight: float
    fraction: float = Field(ge=0, le=1)
    detail: str
    items_done: int
    items_total: int | None
    metrics: dict[str, float] = Field(
        description="bytes_done, bytes_total, bytes_per_s, messages, seconds_done, "
        "seconds_total, speed_x"
    )
    error: str | None


class ItemOut(BaseModel):
    key: str
    label: str
    status: Literal["pending", "running", "done", "rejected", "failed", "skipped"]
    clip_id: str | None
    reason: str | None


class JobProgressOut(BaseModel):
    stages: list[StageOut]
    current_stage: str | None
    overall: float = Field(ge=0, le=1)
    eta_s: float | None = Field(description="Seconds left; null while there is too little data")
    started_at: datetime
    updated_at: datetime
    items: list[ItemOut]


class JobOut(BaseModel):
    id: str
    kind: str
    status: str
    progress: float
    step: str
    error: str | None
    result_ref: str | None
    params: dict[str, str]
    created_at: datetime
    updated_at: datetime
    detail: JobProgressOut | None = Field(description="Stages, items and ETA; null until it starts")


class JobLogLineOut(BaseModel):
    at: datetime
    message: str


class JobAccepted(BaseModel):
    job_id: str
    existing: bool = Field(
        default=False, description="The same work was already queued or running: this is that job"
    )

    @classmethod
    def of(cls, started: JobStarted) -> JobAccepted:
        return cls(job_id=started.job_id, existing=started.existing)


class ClipCopyIn(BaseModel):
    caption: str = Field(max_length=2200, description="TikTok caption (Vietnamese)")
    hashtags: list[Annotated[str, Field(max_length=100)]] = Field(
        max_length=30, description="'#' is added when missing"
    )


class ScanIn(BaseModel):
    url: str = Field(min_length=10, max_length=300, description="Link to a finished live stream")
    max_clips: int | None = Field(
        default=None, ge=1, le=40, description="Default: videos.clips_per_hour of its length"
    )


class SourceQualityOut(BaseModel):
    source: str = Field(description="chat, comments, heatmap or loudness")
    proposed: int = Field(description="Regions this source pointed at")
    passed_ai: int = Field(description="Of those, how many the AI let through")
    approved: int = Field(description="Clips you approved (also scheduled or published)")
    rejected: int = Field(description="Clips you rejected")


class SystemInfoOut(BaseModel):
    version: str
    demo: bool
    job_kinds: list[str]


class AccountOut(BaseModel):
    id: str
    name: str
    method: Literal["browser", "official"]
    status: Literal["connected", "needs_login"]
    created_at: datetime


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=40, description="Letters, digits, '.', '_' or '-'")
    method: Literal["browser", "official"]


class SessionOut(BaseModel):
    video_id: str
    channel_name: str
    title: str
    url: str
    viewers: int
    auto_discovered: bool
    started_at: datetime
    moments: int
    buffer_bytes: int = Field(description="Disk the recording buffer uses now")
    chat_per_min: float = Field(description="Chat messages in the last minute")


class AuthSessionOut(BaseModel):
    enabled: bool = Field(description="True when Studio is password protected")
    authenticated: bool


class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class PasswordIn(BaseModel):
    current_password: str = Field(
        default="", max_length=200, description="Required once a password exists"
    )
    new_password: str = Field(max_length=200, description="8-200 characters")


class CheckOut(BaseModel):
    id: str
    title: str
    severity: Literal["blocker", "warning", "info"]
    passed: bool
    state: Literal["ok", "info", "warning", "blocker"]
    detail: str
    fix_hint: str


class HealthOut(BaseModel):
    checked_at: datetime | None = Field(description="None until the first run")
    overall: Literal["ok", "info", "warning", "blocker"] | None
    can_start: bool = Field(description="False while a blocker is open")
    results: list[CheckOut]


class SetupOut(BaseModel):
    completed: bool
    step: str
    steps: list[str]


class SetupStepIn(BaseModel):
    step: str


class WhisperChoiceOut(BaseModel):
    model: str
    device: str
    compute_type: str


class RecommendationOut(BaseModel):
    tier: str
    cpu_cores: int
    ram_gb: float
    gpu_name: str | None
    gpu_vram_gb: float | None
    ollama_available: bool
    whisper: WhisperChoiceOut
    judge_provider: Literal["llm", "heuristic"]
    llm_model: str | None
    max_sessions: int | None
    installed_models: list[str]


class ModelIn(BaseModel):
    model: str = Field(default="", max_length=100, description="Blank = the model in Settings")


class VersionOut(BaseModel):
    version: str


class Problem(BaseModel):
    """RFC 9457 problem details."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str = ""
    code: str = ""


class ChannelOut(BaseModel):
    id: str
    channel_id: str
    handle: str
    name: str
    status: str
    priority: int
    auto_discovered: bool
    added_at: datetime
    note: str
    clips_7d: int
    avg_score: float | None


class ChannelIn(BaseModel):
    ref: str = Field(min_length=1, max_length=200, description="@handle, channel link or UC… id")
    name: str = Field(default="", max_length=100, description="Display name; blank = the handle")


class ChannelPatch(BaseModel):
    priority: int = Field(description="1 (lowest) – 5 (highest)")


class ChannelStateOut(BaseModel):
    id: str
    status: str
    priority: int
