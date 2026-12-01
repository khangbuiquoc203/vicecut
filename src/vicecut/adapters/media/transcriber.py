"""Local speech-to-text with faster-whisper (Vietnamese by default)."""

from __future__ import annotations

import gc
import logging
import threading
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Protocol

from vicecut.adapters.deps import require
from vicecut.adapters.media.gpu_fault import GpuFault
from vicecut.application.ports import Transcriber
from vicecut.application.progress import ProgressSink, current_progress, metric_values
from vicecut.domain.errors import ExternalServiceError, ViceCutError
from vicecut.domain.language import looks_english
from vicecut.domain.models import Transcript, Word
from vicecut.domain.post_text import has_foreign_script
from vicecut.domain.progress import SECONDS_DONE, SECONDS_TOTAL
from vicecut.domain.subtitles import looks_hallucinated, normalize_text, whisper_prompt

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class WhisperSettings:
    model: str = "small"
    device: str = "auto"
    compute_type: str = "int8"
    language: str = "vi"
    beam_size: int = 5
    vocabulary: tuple[str, ...] = ()  # names/slang that bias spelling (added to the prompt)
    # Conditioning on previous text makes Whisper loop/hallucinate over game audio and music.
    condition_on_previous_text: bool = False
    # A segment is dropped as noise when Whisper is both unsure it is speech and unsure of it.
    max_no_speech_prob: float = 0.6
    min_avg_logprob: float = -1.0
    # Repetition loops ("fort fort fort ...") compress extremely well: drop such segments.
    max_compression_ratio: float = 2.4
    batch_size: int = 0  # > 0: faster-whisper's batched pipeline (hours of audio in minutes)


class FasterWhisperTranscriber:
    """Loads the model once (thread-safe) and returns word-level timestamps."""

    def __init__(self, settings: WhisperSettings, gpu: GpuFault | None = None) -> None:
        self._settings = settings
        self._gpu = gpu or GpuFault()  # shared by the models of one process (see gpu_fault)
        self._model: Any = None
        self._lock = threading.Lock()

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        self._gpu.check()
        try:
            words = self._run(self._load(), media, hint)
        except ViceCutError:  # e.g. the user cancelled the job from a progress callback
            raise
        except Exception as exc:  # faster-whisper/ctranslate2 raise RuntimeError and others
            self._gpu.raise_if_fatal(exc)
            raise ExternalServiceError(f"transcription failed: {exc}") from exc
        return Transcript(words, self._settings.language)

    def _run(self, model: Any, media: Path, hint: str) -> tuple[Word, ...]:
        prompt = whisper_prompt(hint, self._settings.vocabulary)
        batched = self._settings.batch_size > 0
        extra = {"batch_size": self._settings.batch_size} if batched else {}
        runner = (
            require("faster_whisper", "faster-whisper").BatchedInferencePipeline(model)
            if batched
            else model
        )
        segments, info = runner.transcribe(
            str(media),
            **extra,
            language=self._settings.language,
            beam_size=self._settings.beam_size,
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=self._settings.condition_on_previous_text,
            initial_prompt=prompt or None,
        )
        return tuple(self._words(segments, prompt, float(info.duration or 0.0)))

    def _words(self, segments: Iterable[Any], prompt: str, duration_s: float) -> Iterator[Word]:
        progress = current_progress()
        for segment in segments:
            _report_segment(progress, float(segment.end), duration_s)
            if self._is_noise(segment, prompt):
                continue
            for w in segment.words or []:
                text = normalize_text(w.word)
                if text and not has_foreign_script(text):
                    yield Word(text, float(w.start), float(w.end))

    def _is_noise(self, segment: Any, prompt: str) -> bool:
        """Silence/music guesses, repetition loops, invented outros, and (for Vietnamese) the
        English dialogue of game characters picked up from the voice stem."""
        settings = self._settings
        text = str(segment.text)
        unsure = (
            float(segment.no_speech_prob) > settings.max_no_speech_prob
            and float(segment.avg_logprob) < settings.min_avg_logprob
        )
        looping = float(segment.compression_ratio) > settings.max_compression_ratio
        foreign = settings.language == "vi" and looks_english(text)
        return unsure or looping or foreign or looks_hallucinated(text, prompt)

    def release(self) -> None:
        """Frees the model (GPU memory); the next ``transcribe`` loads it again."""
        with self._lock:
            self._model = None
        gc.collect()

    def _load(self) -> Any:
        with self._lock:
            if self._model is None:
                faster_whisper = require("faster_whisper", "faster-whisper")
                self._model = faster_whisper.WhisperModel(
                    self._settings.model,
                    device=self._settings.device,
                    compute_type=self._settings.compute_type,
                )
            return self._model


def _report_segment(progress: ProgressSink, end_s: float, duration_s: float) -> None:
    """faster-whisper yields segments lazily, so ``segment.end`` against the media duration is
    exactly how far the transcription has got."""
    if duration_s <= 0:
        return
    metrics = metric_values(**{SECONDS_DONE: end_s, SECONDS_TOTAL: duration_s})
    progress.update(min(end_s / duration_s, 1.0), None, metrics)


class NullTranscriber:
    """No captions: used when transcription is disabled."""

    def __init__(self, language: str = "vi") -> None:
        self._language = language

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        return Transcript((), self._language)


class VocalSeparator(Protocol):
    def isolate(self, media: Path) -> Path: ...


class VocalIsolatingTranscriber:
    """Decorator: recognise speech on the isolated voice stem; on separation failure fall back
    to the original audio (a slightly worse transcript beats a lost clip)."""

    def __init__(self, inner: Transcriber, separator: VocalSeparator) -> None:
        self._inner = inner
        self._separator = separator

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        try:
            source = self._separator.isolate(media)
        except ExternalServiceError as exc:
            log.warning("vocal isolation skipped: %s", exc)
            source = media
        return self._inner.transcribe(source, hint)


class EnsembleTranscriber:
    """Decorator: the primary recogniser provides words + timing; the others contribute their
    text as ``alternatives`` so the AI reviewer can fix words the primary misheard."""

    def __init__(self, primary: Transcriber, others: Sequence[Transcriber]) -> None:
        self._primary = primary
        self._others = tuple(others)

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        main = self._primary.transcribe(media, hint)
        alternatives: list[str] = []
        for other in self._others:
            try:
                text = other.transcribe(media, hint).text
            except ExternalServiceError as exc:
                log.warning("secondary transcription skipped: %s", exc)
                continue
            if text:
                alternatives.append(text)
        return replace(main, alternatives=tuple(alternatives))
