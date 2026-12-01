"""The GPU speech model: its CUDA libraries are found on their own, and a failure to load them stops
the scan with a clear error instead of hanging the next transcription (measured: it hangs)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from vicecut.adapters.media.cuda_libraries import missing_libraries, wheel_folders
from vicecut.adapters.media.gpu_fault import GpuFault, GpuLibraryError
from vicecut.adapters.media.transcriber import FasterWhisperTranscriber, WhisperSettings
from vicecut.bootstrap.cuda_path import use_cuda_libraries
from vicecut.domain.errors import ConfigError, ExternalServiceError

MISSING = "Library cublas64_12.dll is not found or cannot be loaded"


class FailingModel:
    def __init__(self, message: str) -> None:
        self.message = message
        self.calls = 0

    def transcribe(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        raise RuntimeError(self.message)


def whisper(model: FailingModel, gpu: GpuFault) -> FasterWhisperTranscriber:
    transcriber = FasterWhisperTranscriber(WhisperSettings(device="cuda"), gpu)
    transcriber._model = model  # loaded already
    return transcriber


class TestGpuFault:
    def test_a_missing_library_stops_every_model_for_good(self, tmp_path: Path) -> None:
        gpu = GpuFault()
        first, second = FailingModel(MISSING), FailingModel(MISSING)
        with pytest.raises(GpuLibraryError, match=r"cublas64_12\.dll.*vicecut\[gpu\]"):
            whisper(first, gpu).transcribe(tmp_path / "a.wav")
        # another model, or one rebuilt after a settings change
        with pytest.raises(GpuLibraryError):
            whisper(second, gpu).transcribe(tmp_path / "b.wav")
        assert (first.calls, second.calls) == (1, 0)  # never called again: it would hang
        assert issubclass(GpuLibraryError, ConfigError)  # not a per-clip failure: the job stops

    def test_other_failures_stay_per_clip(self, tmp_path: Path) -> None:
        gpu = GpuFault()
        model = FailingModel("Invalid input features shape")
        with pytest.raises(ExternalServiceError):
            whisper(model, gpu).transcribe(tmp_path / "a.wav")
        with pytest.raises(ExternalServiceError):
            whisper(model, gpu).transcribe(tmp_path / "a.wav")
        assert model.calls == 2


def nvidia_tree(root: Path) -> Path:
    for lib in ("cublas", "cudnn"):
        (root / lib / "bin").mkdir(parents=True)
        (root / lib / "bin" / f"{lib}64.dll").write_bytes(b"")
    (root / "cuda_nvrtc" / "bin").mkdir(parents=True)  # no DLL in it
    (root / "cublas" / "include").mkdir()
    return root


class TestLibraryFolders:
    def test_the_wheels_dll_folders_are_found(self, tmp_path: Path) -> None:
        root = nvidia_tree(tmp_path / "nvidia")
        assert wheel_folders([root]) == [root / "cublas" / "bin", root / "cudnn" / "bin"]
        assert wheel_folders([tmp_path / "absent"]) == []

    def test_they_go_first_on_the_path_once_on_windows(self, tmp_path: Path) -> None:
        folders = wheel_folders([nvidia_tree(tmp_path / "nvidia")])
        environ = {"PATH": r"C:\Windows"}
        assert use_cuda_libraries(environ, folders, "win32") == folders
        use_cuda_libraries(environ, folders, "win32")
        assert environ["PATH"].split(";")[-1] == r"C:\Windows"
        assert environ["PATH"].count("cublas") == 1

    def test_nothing_changes_elsewhere(self, tmp_path: Path) -> None:
        environ = {"PATH": "/usr/bin"}
        assert use_cuda_libraries(environ, [tmp_path], "linux") == []
        assert environ == {"PATH": "/usr/bin"}

    def test_missing_libraries_are_named(self) -> None:
        def load(name: str) -> object:
            if name.startswith("cudnn"):
                raise OSError("not found")
            return SimpleNamespace()

        assert missing_libraries(load) == ["cudnn64_9.dll"]
