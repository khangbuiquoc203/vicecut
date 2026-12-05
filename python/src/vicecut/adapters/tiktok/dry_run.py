"""Publisher that only writes the clip and caption to a folder — for testing the pipeline."""

from __future__ import annotations

import shutil
from pathlib import Path

from vicecut.adapters.tiktok.clip_file import require_clip_file


class DryRunPublisher:
    def __init__(self, out_dir: Path) -> None:
        self._out_dir = out_dir

    def publish(self, account: str, video: Path, caption: str) -> str:
        require_clip_file(video)
        target_dir = self._out_dir / account
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / video.name
        shutil.copy2(video, target)
        target.with_suffix(".txt").write_text(caption, encoding="utf-8")
        return f"dry-run:{target}"
