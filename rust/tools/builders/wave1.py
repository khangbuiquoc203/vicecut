"""Fixtures for the small rules of wave 1: account names, YouTube links, the clip budget and the
clip appeal. Each case stores the answer, or the exact message of the ``DomainError`` it raises,
because the API returns that message to the browser."""

from __future__ import annotations

from collections.abc import Callable

from vicecut.domain.accounts import validate_account_name
from vicecut.domain.clip_appeal import clip_appeal
from vicecut.domain.clip_budget import clips_for
from vicecut.domain.errors import DomainError
from vicecut.domain.scanned_videos import youtube_video_id

NAMES = [
    "main", "  main ", "Alt_2.backup-x", "a", "9lives", "x" * 40, "x" * 41, "", "  ", "../x",
    "a/b", "-x", "_x", ".x", "a b", "a\\b", "Nhà", "main\n", "\u3000main\u3000", "\x1cmain\x1f",
    "main\u200b", "\uff4d\uff41\uff49\uff4e", "a" * 39 + "é",
]  # fmt: skip

ID = "pqUB-DF_9yA"
URLS = [
    f"https://www.youtube.com/watch?v={ID}",
    f"https://www.youtube.com/watch?feature=share&v={ID}&t=60",
    f"https://youtube.com/live/{ID}?si=x",
    f"https://youtu.be/{ID}?t=10",
    f"https://www.youtube.com/shorts/{ID}",
    f"https://m.youtube.com/watch?v={ID}",
    f"https://m.youtu.be/{ID}",
    f"  https://youtu.be/{ID}\n",
    f"https://www.youtube.com/watch?v={ID}&x=1&v=short",
    f"https://www.youtube.com/watch?a=1&v=AAAAAAAAAAA&b=2&v={ID}",
    f"https://www.youtube.com/watch?a=1&v=AAAAAAAAAAA&b=2&v={ID}x",
    f"https://www.youtube.com/watch?v={ID}x",
    f"https://www.youtube.com/watch?v={ID}-",
    f"https://www.youtube.com/watch?v={ID}é",
    f"https://www.youtube.com/watch?v={ID}\u0301",
    f"https://www.youtube.com/watch?v={ID}\u0947",  # a mark Rust calls alphabetic
    f"https://www.youtube.com/watch?v={ID}½",
    f"https://www.youtube.com/watch?x=\n&v={ID}",
    f"https://www.youtube.com/watch?x=&\nv={ID}",
    "https://www.youtube.com/watch?v=Việt_Nam_ơi",
    "https://www.youtube.com/watch?v=½½½½½½½½½½½",
    "https://www.youtube.com/watch?v=éééééééééée",
    f"http://www.youtube.com/watch?v={ID}",
    f"https://WWW.youtube.com/watch?v={ID}",
    f"https://www.youtube.com/watch/?v={ID}",
    f"https://www.youtube.com/live/{ID}",
    f"https://youtube.com/embed/{ID}",
    "https://www.youtube.com/@AnhBaGaming",
    "https://youtu.be/",
    "https://x.com/v=1",
    "https://youtu.be/it's-bad",
    "x" * 150,
    "",
]

DURATIONS = [
    (3600.0, 5), (10800.0, 5), (1800.0, 5), (4680.0, 5), (180.0, 5), (7560.0, 5), (0.0, 5),
    (72000.0, 5), (360.0, 5), (359.9, 5), (1.5, 1), (5400.0, 1), (5399.9, 1), (3600.0, 40),
    (-1.0, 5), (3600.0, 0), (-0.0, 5), (1e-5, 3), (-3600.5, -2), (1e16, 5),
]  # fmt: skip

APPEALS = [(s, a) for s in (-1, 0, 3, 7, 10, 11) for a in (None, -1, 0, 2, 10, 11)]


def _answer(call: Callable[[], object]) -> dict[str, object]:
    try:
        return {"ok": call()}
    except DomainError as error:
        return {"error": str(error)}


def wave1() -> dict[str, object]:
    return {
        "account_names": [
            {"name": n, **_answer(lambda n=n: validate_account_name(n))} for n in NAMES
        ],
        "video_ids": [{"url": u, **_answer(lambda u=u: youtube_video_id(u))} for u in URLS],
        "clips_for": [
            {"duration_s": d, "per_hour": p, **_answer(lambda d=d, p=p: clips_for(d, p))}
            for d, p in DURATIONS
        ],
        "clip_appeal": [
            {"score": s, "action": a, **_answer(lambda s=s, a=a: clip_appeal(s, a))}
            for s, a in APPEALS
        ],
    }
