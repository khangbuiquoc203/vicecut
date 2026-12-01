"""SQLite store implementing ``MomentStore`` and ``PublicationStore`` (thread-safe).

Opening the store applies pending migrations (see ``migrator.py``).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.application.ports import ClipSummary, Clock
from vicecut.domain.models import (
    MomentCandidate,
    MomentStatus,
    Publication,
    PublicationStatus,
    RenderedClip,
    TimeWindow,
    Verdict,
)

_PUBLICATION_COLUMNS = (
    "id, moment_id, account, clip_path, caption, status, created_at, published_at, remote_ref, "
    "error"
)


class SqliteStore:
    def __init__(self, path: Path, clock: Clock) -> None:
        self._db = Database(path, clock)
        self._db.migrate()
        self._clock = clock

    def close(self) -> None:
        self._db.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Cursor]:
        with self._db.transaction() as conn:
            yield conn.cursor()

    @contextmanager
    def _read(self) -> Iterator[sqlite3.Cursor]:
        with self._db.read() as conn:
            yield conn.cursor()

    # --- MomentStore -----------------------------------------------------------------------

    def has_overlapping_moment(self, video_id: str, window: TimeWindow) -> bool:
        """Only moments whose processing ended (rendered or rejected) count: a "detected" one was
        left by a scan cut short, and a failed one may be tried again."""
        with self._read() as cur:
            row = cur.execute(
                "SELECT 1 FROM moments WHERE video_id=? AND start_t < ? AND end_t > ? "
                "AND status IN (?, ?) LIMIT 1",
                (
                    video_id,
                    window.end,
                    window.start,
                    MomentStatus.RENDERED.value,
                    MomentStatus.REJECTED.value,
                ),
            ).fetchone()
        return row is not None

    def save_moment(self, candidate: MomentCandidate) -> None:
        with self._tx() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO moments (id, video_id, channel_name, start_t, end_t, "
                "chat_score, signals, status, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    candidate.id,
                    candidate.stream.video_id,
                    candidate.stream.channel.name,
                    candidate.window.start,
                    candidate.window.end,
                    candidate.chat_score,
                    json.dumps(candidate.signals),
                    MomentStatus.DETECTED.value,
                    "",
                    self._clock.now().isoformat(),
                ),
            )

    def mark_moment(self, moment_id: str, status: MomentStatus, reason: str = "") -> None:
        with self._tx() as cur:
            cur.execute(
                "UPDATE moments SET status=?, reason=? WHERE id=?",
                (status.value, reason, moment_id),
            )

    def save_clip(self, clip: RenderedClip, verdict: Verdict) -> None:
        with self._tx() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO clips (moment_id, path, duration_s, layout, viral_score, "
                "hook, caption, hashtags, category, reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    clip.moment_id,
                    str(clip.path),
                    clip.duration_s,
                    clip.layout.value,
                    verdict.viral_score,
                    verdict.hook,
                    verdict.caption,
                    json.dumps(list(verdict.hashtags), ensure_ascii=False),
                    verdict.category,
                    verdict.reason,
                ),
            )

    def clip_summaries(self) -> Sequence[ClipSummary]:
        with self._read() as cur:
            rows = cur.execute(_CLIP_SUMMARIES).fetchall()
        return [_summary(row) for row in rows]

    def update_clip_hook(self, moment_id: str, hook: str) -> None:
        with self._tx() as cur:
            cur.execute("UPDATE clips SET hook=? WHERE moment_id=?", (hook, moment_id))

    # --- PublicationStore ------------------------------------------------------------------

    def add_publication(self, publication: Publication) -> None:
        with self._tx() as cur:
            cur.execute(
                f"INSERT INTO publications ({_PUBLICATION_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?)",
                _publication_row(publication),
            )

    def update_publication(self, publication: Publication) -> None:
        row = _publication_row(publication)
        with self._tx() as cur:
            cur.execute(
                "UPDATE publications SET moment_id=?, account=?, clip_path=?, caption=?, status=?, "
                "created_at=?, published_at=?, remote_ref=?, error=? WHERE id=?",
                (*row[1:], row[0]),
            )

    def publications_with_status(self, status: PublicationStatus) -> Sequence[Publication]:
        with self._read() as cur:
            rows = cur.execute(
                f"SELECT {_PUBLICATION_COLUMNS} FROM publications WHERE status=? "
                "ORDER BY created_at",
                (status.value,),
            ).fetchall()
        return [_publication_from(r) for r in rows]

    def get_publication(self, publication_id: str) -> Publication | None:
        with self._read() as cur:
            row = cur.execute(
                f"SELECT {_PUBLICATION_COLUMNS} FROM publications WHERE id=?",
                (publication_id,),
            ).fetchone()
        return _publication_from(row) if row else None

    def published_times(self, account: str, since: datetime) -> Sequence[datetime]:
        with self._read() as cur:
            rows = cur.execute(
                "SELECT published_at FROM publications WHERE account=? AND status=? "
                "AND published_at >= ?",
                (account, PublicationStatus.PUBLISHED.value, since.isoformat()),
            ).fetchall()
        return [datetime.fromisoformat(r["published_at"]) for r in rows]

    def counts(self) -> dict[str, dict[str, int]]:
        """Status counts for moments and publications (for the CLI ``status`` command)."""
        with self._read() as cur:
            moments = cur.execute("SELECT status, COUNT(*) n FROM moments GROUP BY status")
            moment_counts = {r["status"]: r["n"] for r in moments.fetchall()}
            pubs = cur.execute("SELECT status, COUNT(*) n FROM publications GROUP BY status")
            publication_counts = {r["status"]: r["n"] for r in pubs.fetchall()}
        return {"moments": moment_counts, "publications": publication_counts}


def _publication_row(p: Publication) -> tuple[str | None, ...]:
    return (
        p.id,
        p.moment_id,
        p.account,
        str(p.clip_path),
        p.caption,
        p.status.value,
        p.created_at.isoformat(),
        p.published_at.isoformat() if p.published_at else None,
        p.remote_ref,
        p.error,
    )


def _publication_from(row: sqlite3.Row) -> Publication:
    return Publication(
        id=row["id"],
        moment_id=row["moment_id"],
        account=row["account"],
        clip_path=Path(row["clip_path"]),
        caption=row["caption"],
        status=PublicationStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        published_at=datetime.fromisoformat(row["published_at"]) if row["published_at"] else None,
        remote_ref=row["remote_ref"],
        error=row["error"],
    )


_CLIP_SUMMARIES = """
SELECT c.moment_id, c.hook, c.path, m.video_id, m.channel_name, m.start_t, m.end_t,
       EXISTS(SELECT 1 FROM publications p
              WHERE p.moment_id = c.moment_id AND p.status = 'published')
FROM clips c LEFT JOIN moments m ON m.id = c.moment_id
ORDER BY c.rowid
"""


def _summary(row: tuple[Any, ...]) -> ClipSummary:
    moment_id, hook, path, video_id, channel, start, end, published = row
    window = None if start is None or end is None else TimeWindow(float(start), float(end))
    return ClipSummary(
        moment_id=str(moment_id),
        hook=str(hook),
        path=Path(str(path)),
        published=bool(published),
        video_id=str(video_id or ""),
        channel_name=str(channel or ""),
        window=window,
    )
