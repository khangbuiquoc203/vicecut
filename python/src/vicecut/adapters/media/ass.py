"""Generates ASS subtitles: word-by-word highlighted captions, a hook title and a credit.

Everything is rendered by libass through a single ffmpeg ``ass`` filter, so Vietnamese
diacritics work as long as the chosen font covers them (Noto Sans, Be Vietnam Pro, DejaVu…).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

from vicecut.domain.hooks import wrap_hook
from vicecut.domain.models import Word
from vicecut.domain.subtitles import CLAUSE_END

_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, \
Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, \
Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font},{size},{primary},&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,\
{outline},0,2,60,60,{margin_v},1
Style: Hook,{font},{hook_size},{primary},&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,\
1,9,4,5,60,60,0,1
Style: Credit,{font},{credit_size},{primary},&H000000FF,&H00000000,&H00000000,-1,0,0,0,\
100,100,0,0,1,3,0,7,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


@dataclass(frozen=True, slots=True)
class CaptionStyle:
    font: str = "Noto Sans"
    font_size: int = 76
    primary: str = "&H00FFFFFF"  # AABBGGRR — white
    highlight: str = "&H0000FFFF"  # yellow
    outline: int = 5
    margin_v: int = 560
    max_words: int = 5  # words after Vietnamese segmentation (a compound counts once)
    max_chunk_s: float = 2.5
    max_chars: int = 22  # one readable line at 1080px wide
    pause_s: float = 0.35  # a speaker pause starts a new line
    max_word_s: float = 1.5  # longest a single word keeps its line on screen
    uppercase: bool = False
    hook_size: int = 84
    hook_line_chars: int = 28  # the hook wraps into at most two balanced lines
    credit_size: int = 38


@dataclass(frozen=True, slots=True)
class Overlay:
    """Hook text shown for ``hook_s`` seconds, credit for the whole clip.

    ``hook_y``: vertical centre of the hook, chosen per layout so it never covers the face.
    A quoted line in the hook ("...") is drawn in the highlight colour.
    """

    hook: str
    hook_s: float
    credit: str
    duration_s: float
    hook_y: int = 330
    # Top of the caption block when the layout needs it elsewhere than the style's bottom margin
    # (e.g. under the video in BLUR_BACKGROUND, away from the game's own subtitles).
    caption_top: int | None = None


def build_ass(
    words: Sequence[Word],
    style: CaptionStyle,
    overlay: Overlay,
    size: tuple[int, int] = (1080, 1920),
    lines: Sequence[Sequence[Word]] = (),
) -> str:
    """``lines``: subtitle lines chosen by meaning (AI review); empty → split heuristically."""
    header = _HEADER.format(
        width=size[0],
        height=size[1],
        font=style.font,
        size=style.font_size,
        primary=style.primary,
        outline=style.outline,
        margin_v=style.margin_v,
        hook_size=style.hook_size,
        credit_size=style.credit_size,
    )
    screen = _screen_lines(words, lines, style, overlay.duration_s)
    events = [
        *_overlay_events(overlay, style, size[0]),
        *_caption_events(screen, style, overlay.duration_s, overlay.caption_top),
    ]
    return header + "\n".join(events) + "\n"


class _LineRules(NamedTuple):
    max_words: int
    max_chunk_s: float
    max_chars: int
    pause_s: float


def chunk_words(
    words: Sequence[Word],
    max_words: int,
    max_chunk_s: float,
    max_chars: int = 10_000,
    pause_s: float = math.inf,
) -> list[list[Word]]:
    """Group consecutive words into short on-screen lines that follow the speech.

    A new line starts when the current one is full (words, characters or duration), when the
    speaker pauses, or after a clause ends (punctuation), so lines match spoken phrases.
    """
    rules = _LineRules(max_words, max_chunk_s, max_chars, pause_s)
    chunks: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        if current and _starts_new_line(current, word, rules):
            chunks.append(current)
            current = []
        current.append(word)
    if current:
        chunks.append(current)
    return chunks


def _starts_new_line(current: Sequence[Word], word: Word, rules: _LineRules) -> bool:
    chars = sum(len(w.text) + 1 for w in current) + len(word.text)
    return (
        len(current) >= rules.max_words
        or word.end - current[0].start > rules.max_chunk_s
        or chars > rules.max_chars
        or word.start - current[-1].end > rules.pause_s
        or current[-1].text.endswith(CLAUSE_END)
    )


def ass_time(seconds: float) -> str:
    centis = max(0, round(seconds * 100))
    hours, rest = divmod(centis, 360_000)
    minutes, rest = divmod(rest, 6_000)
    secs, cs = divmod(rest, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def escape_ass(text: str) -> str:
    """Neutralise characters that ASS treats as override/control syntax."""
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


_OPEN_QUOTES, _CLOSE_QUOTES = ('"', "“"), ('"', "”")
# Pop-in: start small, overshoot, settle; fade out at the end.
_HOOK_ANIMATION = (
    r"\fad(80,300)\fscx55\fscy55\t(0,150,\fscx112\fscy112)\t(150,280,\fscx100\fscy100)"
)


def _overlay_events(overlay: Overlay, style: CaptionStyle, width: int) -> list[str]:
    events: list[str] = []
    if overlay.hook:
        end = min(overlay.hook_s, overlay.duration_s)
        tags = "{" + rf"\an5\pos({width // 2},{overlay.hook_y})" + _HOOK_ANIMATION + "}"
        events.append(_dialogue(0.0, end, "Hook", tags + _hook_text(overlay, style)))
    if overlay.credit:
        events.append(_dialogue(0.0, overlay.duration_s, "Credit", escape_ass(overlay.credit)))
    return events


def _hook_text(overlay: Overlay, style: CaptionStyle) -> str:
    """At most two balanced lines; the quoted line (if any) in the highlight colour, the
    context around it in the normal colour."""
    on, off = _override_colour(style.highlight), _override_colour(style.primary)
    lines = wrap_hook(escape_ass(overlay.hook), style.hook_line_chars)
    tokens = [t for line in lines for t in line.split()]
    coloured = iter(
        "{" + rf"\c{on}" + "}" + t + "{" + rf"\c{off}" + "}" if inside else t
        for t, inside in zip(tokens, _inside_quotes(tokens), strict=True)
    )
    return r"\N".join(" ".join(next(coloured) for _ in line.split()) for line in lines)


def _inside_quotes(tokens: Sequence[str]) -> list[bool]:
    """Which tokens belong to a quotation: Khi xe bay: "ủa | xe | đâu" → the last three."""
    flags: list[bool] = []
    inside = False
    for token in tokens:
        opens = token[:1] in _OPEN_QUOTES
        inside = inside or opens
        flags.append(inside)
        closes = token.rstrip(".,!?…:;)")[-1:] in _CLOSE_QUOTES
        if closes and (len(token) > 1 or not opens):
            inside = False
    return flags


def _screen_lines(
    words: Sequence[Word], lines: Sequence[Sequence[Word]], style: CaptionStyle, duration: float
) -> list[list[Word]]:
    """Semantic lines are kept whole (up to two rows on screen); anything too long, too slow,
    or a transcript without semantic lines falls back to the heuristic splitter."""
    if not lines:
        return _split(_visible(words, duration), style)
    screen: list[list[Word]] = []
    for line in lines:
        visible = _visible(line, duration)
        if visible and _fits_on_screen(visible, style):
            screen.append(visible)
        else:
            screen.extend(_split(visible, style))
    return screen


def _visible(words: Sequence[Word], duration: float) -> list[Word]:
    return [w for w in words if w.start < duration and w.text.strip()]


def _split(words: Sequence[Word], style: CaptionStyle) -> list[list[Word]]:
    return chunk_words(words, style.max_words, style.max_chunk_s, style.max_chars, style.pause_s)


def _fits_on_screen(line: Sequence[Word], style: CaptionStyle) -> bool:
    chars = sum(len(w.text) + 1 for w in line) - 1
    return chars <= 2 * style.max_chars and line[-1].end - line[0].start <= 3 * style.max_chunk_s


def _caption_events(
    lines: Sequence[Sequence[Word]],
    style: CaptionStyle,
    duration: float,
    caption_top: int | None = None,
) -> list[str]:
    position = "" if caption_top is None else "{" + rf"\an8\pos(540,{caption_top})" + "}"
    events: list[str] = []
    for chunk in lines:
        for index, word in enumerate(chunk):
            end = chunk[index + 1].start if index + 1 < len(chunk) else word.end
            # Whisper sometimes stretches a word over a long silence: hide the line instead.
            end = min(end, word.start + style.max_word_s)
            text = position + _highlighted_line(chunk, index, style)
            events.append(
                _dialogue(word.start, min(max(end, word.start + 0.05), duration), "Caption", text)
            )
    return events


def _highlighted_line(chunk: Sequence[Word], active: int, style: CaptionStyle) -> str:
    on, off = _override_colour(style.highlight), _override_colour(style.primary)
    parts = []
    for index, word in enumerate(chunk):
        token = escape_ass(word.text.upper() if style.uppercase else word.text)
        parts.append(f"{{\\c{on}}}{token}{{\\c{off}}}" if index == active else token)
    return " ".join(parts)


def _override_colour(style_colour: str) -> str:
    """'&HAABBGGRR' (style) → '&HBBGGRR&' (inline override)."""
    return f"&H{style_colour[-6:]}&"


def _dialogue(start: float, end: float, style: str, text: str) -> str:
    return f"Dialogue: 0,{ass_time(start)},{ass_time(end)},{style},,0,0,0,,{text}"
