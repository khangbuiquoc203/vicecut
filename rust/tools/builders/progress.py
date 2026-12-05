"""Fixtures for `domain/progress.py`: seeded random runs of stage changes on plans with uneven
weights, the state after every step (overall progress as a bit pattern, statuses, items, the
exact refusal), the stage checks, and Python 3.12's compensated ``sum`` the overall uses."""

from __future__ import annotations

import random
import struct
from collections.abc import Callable
from datetime import UTC, datetime

from vicecut.domain.errors import DomainError
from vicecut.domain.progress import JobProgress, StagePlan, StageProgress

T0 = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)
NAN = float("nan")
PLANS = [
    [("a", 1.0), ("b", 3.0), ("c", 6.0)],
    [("meta", 0.1), ("audio", 0.7), ("speech", 0.2), ("render", 1e-3)],
    [("x", 2.5), ("y", 1e16), ("z", 1.0)],
    [("only", 1.0)],
    [("n", NAN), ("m", 1.0)],
]
FRACTIONS = [-0.5, 0.0, 0.1, 0.3333333333333333, 0.5, 0.9999999999999999, 1.0, 1.5, NAN]
PLAN_CHECKS = [
    ("a", 1.0),
    ("", 1.0),
    ("  ", 1.0),
    ("\x1c", 1.0),
    ("a", 0.0),
    ("a", -1.0),
    ("a", NAN),
]
STAGE_CHECKS = [
    (1.0, 0.0, 0, None), (0.0, 0.0, 0, None), (1.0, 1.5, 0, None), (1.0, NAN, 0, None),
    (NAN, 0.5, 0, None), (1.0, 0.5, -1, None), (1.0, 0.5, 0, -1), (1.0, 1.0, 3, 2),
]  # fmt: skip


def _bits(x: float | None) -> str | None:
    return None if x is None else struct.pack(">d", x).hex()


def _answer(call: Callable[[], object]) -> dict[str, object]:
    try:
        return {"ok": call()}
    except DomainError as error:
        return {"error": str(error)}


def _snapshot(progress: JobProgress) -> dict[str, object]:
    stages = [
        [s.status.value, _bits(s.fraction), s.items_done, s.items_total, s.detail, s.error]
        for s in progress.stages
    ]
    return {
        "overall": _bits(progress.overall),
        "current": progress.current_stage,
        "eta": _bits(progress.eta_s),
        "stages": stages,
    }


def _step(progress: JobProgress, op: list[object]) -> JobProgress:
    name, key = op[0], str(op[1])
    if name == "enter":
        return progress.entering(key, str(op[2]), T0)
    if name == "complete":
        return progress.completed(T0)
    if name == "fail":
        return progress.failing(str(op[2]), T0)
    stage = progress.stage(key)
    if name == "advance":
        changed = stage.advanced(op[2], op[3])  # type: ignore[arg-type]
    elif name == "items":
        changed = stage.with_items(op[2], op[3])  # type: ignore[arg-type]
    elif name == "finish":
        changed = stage.finished()
    else:
        changed = stage.skipped()
    return progress.with_stage(changed, T0)


def _random_op(rng: random.Random, keys: list[str]) -> list[object]:
    key, roll = rng.choice(keys), rng.random()
    choices: list[tuple[float, Callable[[], list[object]]]] = [
        (0.2, lambda: ["enter", key, rng.choice(["", "Downloading", "Đang tải"])]),
        (
            0.45,
            lambda: [
                "advance",
                key,
                rng.choice([*FRACTIONS, None]),
                rng.choice([None, "", "half"]),
            ],
        ),
        (0.6, lambda: ["items", key, rng.randrange(-1, 8), rng.choice([None, 0, 3, 5, -2])]),
        (0.75, lambda: ["finish", key]),
        (0.88, lambda: ["skip", key]),
        (0.94, lambda: ["fail", key, "interrupted"]),
    ]
    return next((make() for limit, make in choices if roll < limit), ["complete", key])


def _run(rng: random.Random, plan: list[tuple[str, float]]) -> dict[str, object]:
    progress = JobProgress.planned(tuple(StagePlan(k, w) for k, w in plan), T0)
    steps = []
    for _ in range(rng.randrange(0, 25)):
        op = _random_op(rng, [k for k, _ in plan] + ["unknown"])
        try:
            progress = _step(progress, op)
            steps.append({"op": _encode(op), **_snapshot(progress)})
        except DomainError as error:
            steps.append({"op": _encode(op), "error": str(error)})
    return {"plan": [[k, _bits(w)] for k, w in plan], "steps": steps}


def _encode(op: list[object]) -> list[object]:
    return [_bits(v) if isinstance(v, float) else v for v in op]


def _sums(count: int) -> list[dict[str, object]]:
    rng = random.Random(7)  # noqa: S311 - test data, not a secret
    pool = [0.1, 0.2, 0.3, 1e16, -1e16, 1.0, -0.0, 1e-300, 1e308, -1e308, float("inf"), 3.0, 0.7]
    cases = []
    for _ in range(count):
        values = [rng.choice([*pool, rng.uniform(-10, 10)]) for _ in range(rng.randrange(0, 9))]
        cases.append({"values": [_bits(v) for v in values], "sum": _bits(sum(values))})
    return cases


def _stage(weight: float, fraction: float, done: int, total: int | None) -> bool:
    return (
        StageProgress("s", weight, fraction=fraction, items_done=done, items_total=total)
        is not None
    )


def progress() -> dict[str, object]:
    rng = random.Random(2026)  # noqa: S311 - test data, not a secret
    return {
        "plans": [
            {"key": k, "weight": _bits(w)} | _answer(lambda k=k, w=w: StagePlan(k, w) is not None)
            for k, w in PLAN_CHECKS
        ],
        "stages": [
            {"weight": _bits(w), "fraction": _bits(f), "done": d, "total": t}
            | _answer(lambda w=w, f=f, d=d, t=t: _stage(w, f, d, t))
            for w, f, d, t in STAGE_CHECKS
        ],
        "runs": [_run(rng, plan) for plan in PLANS for _ in range(25)],
        "sums": _sums(400),
    }
