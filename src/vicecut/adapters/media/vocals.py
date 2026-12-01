"""Speech isolation with Demucs before recognition.

Game streams mix the streamer's voice with music, gunfire and engine noise; Whisper hears
much better on the isolated "vocals" stem. Demucs' own file I/O (torchaudio) is avoided:
ffmpeg decodes to WAV, the stdlib ``wave`` module reads/writes PCM, Demucs only separates.
"""

from __future__ import annotations

import logging
import threading
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vicecut.adapters.deps import require
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.domain.errors import ExternalServiceError

log = logging.getLogger(__name__)
SAMPLE_RATE = 44_100  # Demucs models are trained at 44.1 kHz stereo
MIX_FILE = "mix.wav"
VOCALS_FILE = "vocals.wav"


@dataclass(frozen=True, slots=True)
class SeparatorSettings:
    model: str = "htdemucs_ft"  # fine-tuned hybrid transformer: best vocal stem quality
    device: str = "cuda"
    shifts: int = 2  # random-shift averaging: better quality, ~2x slower
    overlap: float = 0.25


class DemucsVocalSeparator:
    """Writes ``vocals.wav`` (mono, peak-normalised) next to the media and returns its path."""

    def __init__(self, ffmpeg: FfmpegRunner, settings: SeparatorSettings) -> None:
        self._ffmpeg = ffmpeg
        self._settings = settings
        self._model: Any = None
        self._lock = threading.Lock()

    def isolate(self, media: Path) -> Path:
        mix, vocals = media.with_name(MIX_FILE), media.with_name(VOCALS_FILE)
        self._ffmpeg.run(
            ["-i", str(media), "-vn", "-ac", "2", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le",
             str(mix)]
        )  # fmt: skip
        try:
            stem = self._separate(_read_wav(mix))
        except Exception as exc:  # torch/demucs raise many types (OOM, missing weights...)
            raise ExternalServiceError(f"vocal separation failed: {exc}") from exc
        _write_mono_wav(vocals, stem)
        mix.unlink(missing_ok=True)
        return vocals

    def _separate(self, audio: Any) -> Any:
        torch = require("torch", "torch")
        apply_model = require("demucs.apply", "demucs").apply_model
        model = self._load()
        mix = torch.from_numpy(audio).to(self._settings.device)
        ref = mix.mean(0)
        normalised = (mix - ref.mean()) / (ref.std() + 1e-8)
        with torch.no_grad():
            sources = apply_model(
                model,
                normalised[None],
                device=self._settings.device,
                shifts=self._settings.shifts,
                overlap=self._settings.overlap,
                split=True,
            )[0]
        vocals = sources[model.sources.index("vocals")] * (ref.std() + 1e-8) + ref.mean()
        return vocals.mean(0).cpu().numpy()

    def _load(self) -> Any:
        with self._lock:
            if self._model is None:
                pretrained = require("demucs.pretrained", "demucs")
                self._model = pretrained.get_model(self._settings.model)
                self._model.to(self._settings.device).eval()
            return self._model


def _read_wav(path: Path) -> Any:
    np = require("numpy", "numpy")
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    pcm = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    return np.ascontiguousarray(pcm.reshape(-1, channels).T)


def _write_mono_wav(path: Path, samples: Any) -> None:
    np = require("numpy", "numpy")
    peak = float(np.abs(samples).max()) or 1.0
    pcm = (samples / peak * 0.89 * 32767).astype(np.int16)  # -1 dBFS
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(pcm.tobytes())
