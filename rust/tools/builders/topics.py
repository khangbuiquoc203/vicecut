"""Fixtures for `domain/topics.py`: titles that are and are not about GTA 6."""

from __future__ import annotations

from vicecut.domain.topics import mentions_gta6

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
