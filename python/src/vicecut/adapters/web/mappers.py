"""Application DTOs / domain objects → API schemas."""

from __future__ import annotations

from vicecut.adapters.web.schemas import (
    AccountOut,
    ChannelOut,
    ChannelStateOut,
    CheckOut,
    ClipDetailOut,
    ClipOut,
    HealthOut,
    JobLogLineOut,
    JobOut,
    JobProgressOut,
    PublicationOut,
    RecommendationOut,
    SessionOut,
    SetupOut,
    WhisperChoiceOut,
)
from vicecut.application.live_board import ActiveSession
from vicecut.application.ports import JobRecord
from vicecut.application.queries import ChannelListItem, ClipDetail, ClipListItem, PublicationItem
from vicecut.application.use_cases.setup import Advice
from vicecut.domain.accounts import Account
from vicecut.domain.channels import FollowedChannel
from vicecut.domain.health import HealthReport
from vicecut.domain.progress import JobLogLine, JobProgress
from vicecut.domain.progress_codec import progress_to_dict
from vicecut.domain.settings_sections import JudgeProvider
from vicecut.domain.setup import STEPS, SetupProgress


def clip_out(item: ClipListItem) -> ClipOut:
    version = f"/api/v1/clips/{item.id}/versions/1"
    return ClipOut(
        id=item.id,
        hook=item.hook,
        channel_name=item.channel_name,
        status=item.status,
        viral_score=item.viral_score,
        duration_s=item.duration_s,
        layout=item.layout,
        created_at=item.created_at,
        media_url=f"{version}/media" if item.has_media else None,
        thumbnail_url=f"{version}/thumbnail" if item.has_media else None,
    )


def clip_detail_out(detail: ClipDetail) -> ClipDetailOut:
    base = clip_out(detail.item).model_dump()
    return ClipDetailOut(
        **base,
        caption=detail.caption,
        hashtags=list(detail.hashtags),
        category=detail.category,
        reason=detail.reason,
        video_id=detail.video_id,
        chat_score=detail.chat_score,
        window_start_s=detail.window_start_s,
        window_end_s=detail.window_end_s,
    )


def publication_out(item: PublicationItem) -> PublicationOut:
    return PublicationOut(
        id=item.id,
        clip_id=item.clip_id,
        account=item.account,
        status=item.status,
        caption=item.caption,
        created_at=item.created_at,
        published_at=item.published_at,
        remote_ref=item.remote_ref,
        error=item.error,
    )


def job_out(record: JobRecord) -> JobOut:
    job = record.job
    return JobOut(
        id=job.id,
        kind=job.kind,
        status=job.status.value,
        progress=job.progress,
        step=job.step,
        error=job.error,
        result_ref=job.result_ref,
        params=dict(record.params),
        created_at=record.created_at,
        updated_at=record.updated_at,
        detail=None if job.detail is None else progress_out(job.detail),
    )


def progress_out(progress: JobProgress) -> JobProgressOut:
    return JobProgressOut.model_validate(progress_to_dict(progress))


def job_log_out(line: JobLogLine) -> JobLogLineOut:
    return JobLogLineOut(at=line.at, message=line.message)


def channel_out(item: ChannelListItem) -> ChannelOut:
    return ChannelOut(
        id=item.id,
        channel_id=item.channel_id,
        handle=item.handle,
        name=item.name,
        status=item.status,
        priority=item.priority,
        auto_discovered=item.auto_discovered,
        added_at=item.added_at,
        note=item.note,
        clips_7d=item.clips_7d,
        avg_score=item.avg_score,
    )


def channel_state_out(channel: FollowedChannel) -> ChannelStateOut:
    return ChannelStateOut(id=channel.id, status=channel.status.value, priority=channel.priority)


def account_out(account: Account) -> AccountOut:
    return AccountOut(
        id=account.id,
        name=account.name,
        method=account.method.value,
        status=account.status.value,
        created_at=account.created_at,
    )


def session_out(session: ActiveSession) -> SessionOut:
    return SessionOut(
        video_id=session.video_id,
        channel_name=session.channel_name,
        title=session.title,
        url=session.url,
        viewers=session.viewers,
        auto_discovered=session.auto_discovered,
        started_at=session.started_at,
        moments=session.moments,
        buffer_bytes=session.buffer_bytes,
        chat_per_min=session.chat_per_min,
    )


def health_out(report: HealthReport | None) -> HealthOut:
    if report is None:
        return HealthOut(checked_at=None, overall=None, can_start=True, results=[])
    return HealthOut(
        checked_at=report.checked_at,
        overall=report.overall.value,
        can_start=report.can_start,
        results=[
            CheckOut(
                id=r.check_id,
                title=r.title,
                severity=r.severity.value,
                passed=r.passed,
                state=r.state.value,
                detail=r.detail,
                fix_hint=r.fix_hint,
            )
            for r in report.results
        ],
    )


def setup_out(progress: SetupProgress) -> SetupOut:
    return SetupOut(
        completed=progress.completed, step=progress.step.value, steps=[s.value for s in STEPS]
    )


def recommendation_out(advice: Advice, installed: tuple[str, ...]) -> RecommendationOut:
    p, r = advice.profile, advice.recommendation
    return RecommendationOut(
        tier=r.tier.value,
        cpu_cores=p.cpu_cores,
        ram_gb=round(p.ram_gb, 1),
        gpu_name=p.gpu.name if p.gpu else None,
        gpu_vram_gb=round(p.gpu.vram_gb, 1) if p.gpu else None,
        ollama_available=p.ollama_available,
        whisper=WhisperChoiceOut(
            model=r.whisper.model, device=r.whisper.device, compute_type=r.whisper.compute_type
        ),
        judge_provider="llm" if r.judge_provider == JudgeProvider.LLM else "heuristic",
        llm_model=r.llm_model,
        max_sessions=r.max_sessions,
        installed_models=list(installed),
    )
