"""Record what the Python domain answers, as JSON fixtures the Rust tests compare against.

``rust-anything bridge`` cannot take dataclasses (rust/DECISIONS.md, ADR-020), so pure functions
and value objects are pinned here instead: each builder calls the original on hard inputs
(Vietnamese text, look-alike Unicode, edge numbers) and stores inputs and answers. Run
``python rust/tools/record_fixtures.py`` after a change to the Python domain; ``--check`` fails
when a stored fixture no longer matches the Python code.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from vicecut.domain.eta import SpeedEstimate
from vicecut.domain.language import looks_english, looks_vietnamese
from vicecut.domain.topics import mentions_gta6

FIXTURES = Path(__file__).resolve().parents[1] / "crates" / "vicecut-domain" / "tests" / "fixtures"

TITLES = [
    "Live GTA 6 cùng anh em",
    "GTA VI — Vice City",
    "gtavi speedrun",
    "Grand Theft Auto VI ngày đầu",
    "Leo rank Valorant cực căng",
    "GTA 5 online",
    "GTA V roleplay",
    "gta viking",
    "gta-6",
    "gta_vi",
    "GTA  6",
    "gta6x",
    "GTA6",
    "xgta6",
    "gta\t6",
    "gta 60",
    "gta vii",
    "GTA VI.",
    "(gta6)",
    "",
    "grand  theft  auto 6",
    "grand theft auto v",
    "GRAND THEFT AUTO VI",
    "gta ⅵ",
    "gta ６",
    "gta 6 live",
    "gta 6",
    "gta 6",
    "gta 6é",
    "gta 6_",
    "gta 6ạ",
    "ǵta 6",
    "gta VΙ",
    "gtα 6",
    "G T A 6",
    "gta--6",
    "gta - 6",
    "gtavi!",
    "gtavii",
    "Gta Vi Việt Nam",
    "gta 6٣",
]


def topics() -> dict[str, object]:
    return {"mentions_gta6": [{"text": t, "answer": mentions_gta6(t)} for t in TITLES]}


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


PHRASES = [
    "Chơi GTA 6 cùng anh em",
    "chơi game",
    "ĐƯỜNG ĐUA",
    "Ăn gà",
    "đ",
    "Đ",
    "ăn",
    "ĂÂ",
    "xin chao ban",
    "what the fuck is that man",
    "Get out of my room, now!",
    "you are the one",
    "We got this, right?",
    "there is no way",
    "anh em ơi what the fuck",
    "I'm going back to the car",
    "it's my car you know",
    "Leo rank Valorant cực căng",
    "ok ok ok ok",
    "the the the",
    "THE YOU THERE IS",
    "\"the\" 'you' (is) to",
    "the\x1cyou\x1dis\x1eto\x1fnow",
    "the\u0085you is to",
    "the\u200byou\u200bis\u200bto",
    "the you is ...",
    "one, two, three, four",
    "the\tyou\nis\rto",
    "the\x0bto\x0cyou is",
    "Ỳ ỷ",
    "ǹ ň",
    "the you Ǎ is to",
    "theyou isto",
    "",
    "   ",
    "!!! ??? ... ,,,",
    "DON'T CAN'T I'M IT'S",
    "İt's the one",
    "ΣΑΣ the you is",
    "ﬁ the you is to",
    "Thằng này hay vãi",
]


def language() -> dict[str, object]:
    return {
        "phrases": [
            {"text": t, "vietnamese": looks_vietnamese(t), "english": looks_english(t)}
            for t in PHRASES
        ]
    }


BUILDERS: dict[str, Callable[[], dict[str, object]]] = {
    "topics": topics,
    "eta": eta,
    "language": language,
}


def render(build: Callable[[], dict[str, object]]) -> str:
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when a fixture is stale")
    args = parser.parse_args()
    stale = []
    for name, build in BUILDERS.items():
        path, text = FIXTURES / f"{name}.json", render(build)
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        print(f"stale fixtures (run python rust/tools/record_fixtures.py): {', '.join(stale)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
