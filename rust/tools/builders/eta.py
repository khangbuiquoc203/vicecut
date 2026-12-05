"""Fixtures for `domain/eta.py`: progress runs and the estimate after each step."""

from __future__ import annotations

from vicecut.domain.eta import SpeedEstimate

SPEED_RUNS: list[list[tuple[float, float]]] = [
    [(0, 0.0), (1, 0.1)],
    [(0, 0.0), (1, 0.1), (2, 0.2), (3, 0.3)],
    [(float(s), s * 0.05) for s in range(11)],
    [(float(s), 0.01 * (s + 1)) for s in range(8)]
    + [(float(s), 0.08 + 0.1 * (s - 7)) for s in range(8, 16)],
    [(float(s), s * 1e-6) for s in range(30)],
    [(float(s), s * 0.0005) for s in range(30)],
    [(s * 10.0, s * 3e-6) for s in range(400)],
    [(float(s), 0.3) for s in range(12)],
    [(0, 0.5), (0, 0.6), (-1, 0.7), (6, 0.4), (7, 0.9), (8, 1.2)],
    [(0.5, 0.0), (2.25, 0.125), (4.0, 0.375), (6.75, 0.5), (9.5, 0.875)],
]


def eta() -> dict[str, object]:
    runs = []
    for run in SPEED_RUNS:
        estimate, steps = SpeedEstimate(), []
        for t, fraction in run:
            estimate = estimate.observe(t, fraction)
            steps.append(
                {
                    "t": t,
                    "fraction": fraction,
                    "samples": estimate.samples,
                    "speed": estimate.speed,
                    "reliable": estimate.reliable,
                    "seconds_left": estimate.seconds_left(fraction),
                    "seconds_total": estimate.seconds_total(),
                }
            )
        runs.append(steps)
    return {"speed_runs": runs}
