"""yt-dlp ``progress_hooks`` -> the application's ``ProgressSink``.

yt-dlp may download several files for one video (video, audio, chat): the byte counts of the files
that finished are added up, so the figures only ever grow.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vicecut.application.progress import ProgressSink, metric_values
from vicecut.domain.progress import BYTES_DONE, BYTES_PER_S, BYTES_TOTAL


class YtDlpProgress:
    """Pass an instance in ``progress_hooks``; ``label`` says what is being fetched."""

    def __init__(self, sink: ProgressSink, label: str) -> None:
        self._sink = sink
        self._label = label
        self._finished_bytes = 0.0
        self._finished_total = 0.0

    def __call__(self, event: Mapping[str, Any]) -> None:
        status = event.get("status")
        if status == "finished":
            done = _number(event.get("downloaded_bytes")) or 0.0
            self._finished_bytes += done
            self._finished_total += _number(event.get("total_bytes")) or done
        elif status == "downloading":
            self._downloading(event)

    def _downloading(self, event: Mapping[str, Any]) -> None:
        done = _number(event.get("downloaded_bytes")) or 0.0
        total = _number(event.get("total_bytes")) or _number(event.get("total_bytes_estimate"))
        all_done = self._finished_bytes + done
        all_total = self._finished_total + total if total else None
        metrics = metric_values(
            **{
                BYTES_DONE: all_done,
                BYTES_TOTAL: all_total,
                BYTES_PER_S: _number(event.get("speed")),
            }
        )
        self._sink.update(
            _fraction(event, all_done, all_total), f"Downloading {self._label}", metrics
        )


def _fraction(event: Mapping[str, Any], done: float, total: float | None) -> float | None:
    if total and total > 0:
        return min(done / total, 1.0)
    index, count = _number(event.get("fragment_index")), _number(event.get("fragment_count"))
    if index is not None and count:
        return min(index / count, 1.0)
    return None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)
