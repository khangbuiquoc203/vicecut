"""``SpeechSkimmer``: a whole video's speech in one fast pass, for choosing moments (ADR 0012).

Only the audio track is downloaded. A fast Whisper model (large-v3-turbo by default) runs in
faster-whisper's batched pipeline with greedy decoding, then leaves the GPU: the language model
that reads the speech next, and the full models that transcribe the kept clips, need the room.
"""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from vicecut.adapters.media.gpu_fault import GpuFault
from vicecut.adapters.media.transcriber import FasterWhisperTranscriber, WhisperSettings
from vicecut.adapters.youtube.audio_track import download_audio
from vicecut.application.progress import current_progress
from vicecut.domain.models import Transcript
from vicecut.domain.video import VideoMetadata

BATCH_SIZE = 16


def skim_settings(model: str, device: str, compute_type: str, language: str) -> WhisperSettings:
    """Greedy decoding in batches: moments are chosen from it, the kept clips get the full pass."""
    return WhisperSettings(
        model, device, compute_type, language, beam_size=1, batch_size=BATCH_SIZE
    )


class WhisperSpeechSkimmer:
    def __init__(
        self,
        settings: WhisperSettings,
        work_root: Path,
        extra: Callable[[], Mapping[str, Any]] = dict,
        gpu: GpuFault | None = None,
    ) -> None:
        self._whisper = FasterWhisperTranscriber(settings, gpu)
        self._work_root = work_root
        self._extra = extra

    def skim(self, video: VideoMetadata) -> Transcript:
        self._work_root.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="speech-", dir=self._work_root))
        try:
            audio = download_audio(video, workdir, self._extra())
            current_progress().update(0.0, "Transcribing the whole video")
            return self._whisper.transcribe(audio, video.stream.title)
        finally:
            self._whisper.release()
            shutil.rmtree(workdir, ignore_errors=True)  # the audio is not kept
