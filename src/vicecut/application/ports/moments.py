"""Ports for finding moments in a past video: what is known about it, comments, loudness, the AI
that trims a clip, and the cut itself. Nothing here imports an adapter."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from vicecut.domain.clip_trim import Trim, TrimLimits
from vicecut.domain.comment_signals import CommentText
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import (
    ChatLine,
    LiveStream,
    MomentCandidate,
    ProducedClip,
    TimeWindow,
    Transcript,
    Verdict,
)
from vicecut.domain.screen import Webcam
from vicecut.domain.speech_moments import SpeechPick
from vicecut.domain.video import VideoMetadata


class VideoInspector(Protocol):
    def inspect(self, url: str) -> VideoMetadata:
        """Metadata without downloading the video. Raises ``LoginRequiredError`` when YouTube wants
        a signed-in session (age restriction)."""
        ...


@dataclass(frozen=True, slots=True)
class CommentBatch:
    comments: tuple[CommentText, ...] = ()
    disabled: bool = False


class CommentFetcher(Protocol):
    def fetch(self, stream: LiveStream, limit: int) -> CommentBatch:
        """The top ``limit`` comments (no replies). Comments being off is a result, not an error."""
        ...


@dataclass(frozen=True, slots=True)
class LoudnessCurve:
    db_per_second: tuple[float, ...]
    downloaded_bytes: int = 0  # the audio-only download that was needed to measure it


class LoudnessMeter(Protocol):
    def measure(self, video: VideoMetadata) -> LoudnessCurve:
        """Downloads only the audio track and returns one level (dB) per second."""
        ...


class SpeechSkimmer(Protocol):
    def skim(self, video: VideoMetadata) -> Transcript:
        """The whole video's speech in one fast pass (only the audio track is downloaded).
        Raises ``ExternalServiceError``."""
        ...


class SpeechMomentJudge(Protocol):
    def pick(self, lines: Sequence[str], title: str) -> list[SpeechPick]:
        """The numbered lines ("#3 [1:02:05] text") worth a clip.
        Raises ``ExternalServiceError``."""
        ...


@dataclass(frozen=True, slots=True)
class TrimRequest:
    """What the AI sees: the region's transcript with times, where the interest peaks, chat."""

    stream: LiveStream
    transcript: Transcript
    region_s: float
    peak_s: float  # seconds from the region start
    limits: TrimLimits
    chat_lines: tuple[ChatLine, ...] = ()
    sources: tuple[str, ...] = ()


class ClipTrimmer(Protocol):
    def propose(self, request: TrimRequest) -> tuple[float, float] | None:
        """``(start, end)`` in seconds from the region start, or ``None`` when it has no opinion.
        Raises ``ExternalServiceError`` when the AI is unreachable; the caller falls back."""
        ...


class MediaCutter(Protocol):
    def cut(self, source: Path, start_s: float, end_s: float, output: Path) -> None:
        """Cut ``[start_s, end_s]`` out of a local file, frame-accurately."""
        ...


class QualityFootage(Protocol):
    def fetch_at(
        self,
        stream: LiveStream,
        window: TimeWindow,
        workdir: Path,
        height: int,
        name: str = "source",
    ) -> Path:
        """``window`` at most ``height`` pixels high, saved as ``workdir/<name>.<ext>``."""
        ...


@dataclass(frozen=True, slots=True)
class RegionContext:
    """Per-scan knobs for turning a region into a clip."""

    limits: TrimLimits
    ai_trim: bool = True
    region_peak_s: float = 0.0  # absolute, on the video's timeline
    sources: tuple[str, ...] = ()
    analysis_height: int = 1080  # the region is downloaded at this height; a kept clip at full
    speech: Transcript | None = None  # the region's words from the whole-video pass (ADR 0013)


@dataclass(frozen=True, slots=True)
class TrimmedClip:
    """A region downloaded, transcribed and cut to the clip, not rated yet (the chat replay may
    still be loading: the rating waits for it)."""

    candidate: MomentCandidate
    source: Path  # the trimmed clip footage
    transcript: Transcript  # of the trimmed clip
    trim: Trim
    analysis_height: int = 1080


@dataclass(frozen=True, slots=True)
class PreparedClip:
    """A region downloaded, trimmed and rated, waiting to be rendered (or dropped)."""

    candidate: MomentCandidate
    source: Path  # the trimmed clip footage
    transcript: Transcript  # of the trimmed clip
    verdict: Verdict
    trim: Trim
    chat_lines: tuple[ChatLine, ...]
    spike_offset_s: float  # the peak, seconds from the clip start
    analysis_height: int = 1080  # the height ``source`` was downloaded at
    meets_bar: bool = True  # rated at least ``min_viral_score``; below it, used to reach the count
    scene: str = ""  # what the picture shows (the picture check), context for the hook
    action: int | None = None  # how much happens on screen, 0-10 (the picture check)
    webcam: Webcam | None = None  # the video's webcam overlay, found among all its clips


class RegionProducer(Protocol):
    """A region goes through four steps; the first and last two run one region at a time, the
    download (the slow, waiting part) may run for several regions at once."""

    def start_region(self, candidate: MomentCandidate) -> bool:
        """Record the region. ``False`` = it overlaps a moment that was already processed."""
        ...

    def download_region(self, candidate: MomentCandidate, context: RegionContext) -> Path:
        """Download the region at analysis quality. Thread-safe; raises ``ExternalServiceError``."""
        ...

    def fail_region(self, candidate: MomentCandidate, error: ExternalServiceError) -> None:
        """Record a region whose download failed."""
        ...

    def prepare_region(
        self, candidate: MomentCandidate, context: RegionContext, footage: Path
    ) -> TrimmedClip | None:
        """Transcribe and trim a downloaded region. ``None`` = failed (the reason is recorded)."""
        ...

    def rate_region(self, trimmed: TrimmedClip, candidate: MomentCandidate) -> PreparedClip | None:
        """Rate a trimmed clip; ``candidate`` is its moment with what the audience did by now.
        ``None`` = failed, or rated 0 (unusable: the reason is recorded)."""
        ...

    def find_webcam(self, rated: Sequence[PreparedClip]) -> Webcam | None:
        """The video's webcam overlay, from every rated clip's footage (before any is dropped)."""
        ...

    def check_picture(self, prepared: PreparedClip) -> PreparedClip | None:
        """The clip with what its picture shows (the vision model); ``None`` = it shows another
        game (the clip is dropped, the reason recorded)."""
        ...

    def release_picture_model(self) -> None:
        """Free the vision model once every picture check is done."""
        ...

    def sharpen(self, prepared: PreparedClip) -> PreparedClip:
        """The clip in full quality when it was analysed smaller. Thread-safe; raises
        ``ExternalServiceError`` (the caller then renders the small copy)."""
        ...

    def transcribe_final(self, prepared: PreparedClip) -> PreparedClip:
        """Full speech recognition of the clip (no language model)."""
        ...

    def review_subtitles(self, prepared: PreparedClip) -> PreparedClip:
        """AI review of the final subtitles (the subtitle model)."""
        ...

    def write_hook(self, prepared: PreparedClip) -> PreparedClip:
        """The hook title (the hook model)."""
        ...

    def render_prepared(self, prepared: PreparedClip) -> ProducedClip:
        """Encode and record the clip. Each step raises ``ExternalServiceError`` on failure."""
        ...

    def discard(self, prepared: PreparedClip, reason: str) -> None:
        """Keep the record of a rated region that is not rendered."""
        ...
