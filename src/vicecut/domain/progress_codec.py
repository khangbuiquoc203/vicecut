"""``JobProgress`` <-> plain JSON data (the database column and the ``job.progress`` event)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from vicecut.domain.errors import DomainError
from vicecut.domain.progress import (
    ItemProgress,
    ItemStatus,
    JobProgress,
    StageProgress,
    StageStatus,
)

Json = Mapping[str, object]


def progress_to_dict(progress: JobProgress) -> dict[str, object]:
    return {
        "stages": [_stage_to_dict(s) for s in progress.stages],
        "current_stage": progress.current_stage,
        "overall": progress.overall,
        "eta_s": progress.eta_s,
        "started_at": progress.started_at.isoformat(),
        "updated_at": progress.updated_at.isoformat(),
        "items": [_item_to_dict(i) for i in progress.items],
    }


def progress_from_dict(data: Json) -> JobProgress:
    return JobProgress(
        stages=tuple(_stage_from_dict(s) for s in _objects(data.get("stages"))),
        started_at=datetime.fromisoformat(_text(data.get("started_at"))),
        updated_at=datetime.fromisoformat(_text(data.get("updated_at"))),
        current_stage=_optional_text(data.get("current_stage")),
        eta_s=_optional_number(data.get("eta_s")),
        items=tuple(_item_from_dict(i) for i in _objects(data.get("items"))),
    )


def _stage_to_dict(stage: StageProgress) -> dict[str, object]:
    return {
        "key": stage.key,
        "status": stage.status.value,
        "weight": stage.weight,
        "fraction": stage.fraction,
        "detail": stage.detail,
        "items_done": stage.items_done,
        "items_total": stage.items_total,
        "metrics": dict(stage.metrics),
        "error": stage.error,
    }


def _stage_from_dict(data: Json) -> StageProgress:
    total = _optional_number(data.get("items_total"))
    metrics = data.get("metrics")
    return StageProgress(
        key=_text(data.get("key")),
        weight=_number(data.get("weight")),
        status=StageStatus(_text(data.get("status"))),
        fraction=_number(data.get("fraction")),
        detail=_text(data.get("detail")),
        items_done=int(_number(data.get("items_done"))),
        items_total=None if total is None else int(total),
        metrics={k: _number(v) for k, v in metrics.items()} if isinstance(metrics, Mapping) else {},
        error=_optional_text(data.get("error")),
    )


def _item_to_dict(item: ItemProgress) -> dict[str, object]:
    return {
        "key": item.key,
        "label": item.label,
        "status": item.status.value,
        "clip_id": item.clip_id,
        "reason": item.reason,
    }


def _item_from_dict(data: Json) -> ItemProgress:
    return ItemProgress(
        key=_text(data.get("key")),
        label=_text(data.get("label")),
        status=ItemStatus(_text(data.get("status"))),
        clip_id=_optional_text(data.get("clip_id")),
        reason=_optional_text(data.get("reason")),
    )


def _objects(value: object) -> list[Json]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, Mapping) for v in value):
        raise DomainError("progress data: a list of objects was expected")
    return list(value)


def _text(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise DomainError("progress data: text was expected")
    return value


def _optional_text(value: object) -> str | None:
    return None if value is None else _text(value)


def _number(value: object) -> float:
    if value is None:
        return 0.0
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise DomainError("progress data: a number was expected")
    return float(value)


def _optional_number(value: object) -> float | None:
    return None if value is None else _number(value)
