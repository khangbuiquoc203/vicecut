"""``vicecut hooks-eval``: run the real hook writer on the fixtures and on recent clips and write
an HTML report to judge by eye ("funny" cannot be unit-tested). All text is HTML-escaped: the
transcript, chat and model output are untrusted."""

from __future__ import annotations

import html
import json
import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from vicecut.application.hooks import DEFAULT_TEMPLATE
from vicecut.application.ports import HookRequest, HookWriter, MomentStore
from vicecut.application.rehook import RehookService
from vicecut.domain.errors import ViceCutError
from vicecut.domain.hooks import HookDecision
from vicecut.domain.models import Channel, ChatLine, LiveStream, Transcript, Word
from vicecut.domain.transcript_lines import format_chat, format_transcript, spoken_lines

log = logging.getLogger(__name__)
_WORD_STEP_S = 0.3
_EXCERPT_BEFORE_S, _EXCERPT_AFTER_S = 20.0, 10.0


@dataclass(frozen=True, slots=True)
class EvalCase:
    name: str
    situation: str
    request: HookRequest
    old_hook: str


@dataclass(frozen=True, slots=True)
class EvalResult:
    case: EvalCase
    decision: HookDecision | None
    error: str
    seconds: float


def load_fixture(path: Path) -> EvalCase:
    data = json.loads(path.read_text(encoding="utf-8"))
    words = [
        Word(token, float(start) + i * _WORD_STEP_S, float(start) + i * _WORD_STEP_S + 0.25)
        for start, text in data["lines"]
        for i, token in enumerate(str(text).split())
    ]
    stream = LiveStream(data["id"], Channel("", "", data["channel"]), data["title"], False)
    chat = tuple(ChatLine(float(t), str(user), str(text)) for t, user, text in data["chat"])
    request = HookRequest(
        stream, Transcript(tuple(words), "vi"), chat, float(data["spike_offset_s"])
    )
    old = DEFAULT_TEMPLATE.format(streamer=data["channel"])
    return EvalCase(data["id"], data["situation"], request, old)


def fixture_cases(folder: Path) -> list[EvalCase]:
    return [load_fixture(path) for path in sorted(folder.glob("*.json"))]


def clip_cases(rehook: RehookService, store: MomentStore, limit: int) -> list[EvalCase]:
    """Recent clips; contexts missing for old clips are rebuilt from their footage."""
    cases: list[EvalCase] = []
    for summary in list(store.clip_summaries())[-limit:] if limit > 0 else []:
        try:
            context = rehook.context_for(summary)
        except ViceCutError as exc:
            log.warning("clip %s skipped: %s", summary.moment_id, exc)
            continue
        cases.append(
            EvalCase(f"clip {summary.moment_id}", "clip thật", context.request, summary.hook)
        )
    return cases


def evaluate(writer: HookWriter, cases: Sequence[EvalCase]) -> list[EvalResult]:
    results: list[EvalResult] = []
    for case in cases:
        started = time.monotonic()
        try:
            decision, error = writer.write(case.request), ""
        except ViceCutError as exc:
            decision, error = None, str(exc)
        results.append(EvalResult(case, decision, error, time.monotonic() - started))
        log.info("%s → %s", case.name, decision.chosen.text if decision else error)
    return results


def render_report(results: Sequence[EvalResult]) -> str:
    body = "\n".join(_case_html(result) for result in results)
    head = f"<meta charset='utf-8'><title>Hook eval</title>{_STYLE}"
    title = f"<h1>Đánh giá hook ({len(results)} trường hợp)</h1>"
    return f"<!doctype html><html lang='vi'><head>{head}</head><body>{title}{body}</body></html>"


def _case_html(result: EvalResult) -> str:
    case, decision = result.case, result.decision
    chosen = _e(decision.chosen.text) if decision else f"<em>lỗi: {_e(result.error)}</em>"
    meta = f"{_e(case.situation)} · {result.seconds:.0f}s"
    return (
        f"<section><h2>{_e(case.name)} <small>{meta}</small></h2>"
        f"<p class='old'>Hook cũ: {_e(case.old_hook)}</p><p class='new'>Hook mới: {chosen}</p>"
        f"{_candidates_html(decision)}<details><summary>Transcript & chat</summary>"
        f"<pre>{_e(_excerpt(case.request))}</pre></details></section>"
    )


def _candidates_html(decision: HookDecision | None) -> str:
    if decision is None:
        return ""
    rows = "".join(
        f"<tr class='{'chosen' if c == decision.chosen else ''}'><td>{c.kind.value}</td>"
        f"<td>{_e(c.text)}</td><td>{c.humor_score:g}</td><td>{_e(c.reason)}</td></tr>"
        for c in decision.candidates
    )
    rejected = "".join(
        f"<li>{_e(text)} — <em>{_e(why)}</em></li>" for text, why in decision.rejected
    )
    header = "<tr><th>loại</th><th>ứng viên</th><th>điểm hài</th><th>lý do</th></tr>"
    table = f"<table>{header}{rows}</table>"
    return table + (f"<p>Bị loại bởi HookPolicy:</p><ul>{rejected}</ul>" if rejected else "")


def _excerpt(request: HookRequest) -> str:
    spike = request.spike_offset_s
    lines = [
        line
        for line in spoken_lines(request.transcript)
        if spike - _EXCERPT_BEFORE_S <= line.start <= spike + _EXCERPT_AFTER_S
    ]
    rows = [*format_transcript(lines, spike), "", "CHAT:", *format_chat(request.chat_lines)]
    return "\n".join(rows)


def _e(text: str) -> str:
    return html.escape(text, quote=True)


_STYLE = """<style>
:root{--bg:#fbfaf7;--fg:#1f1d1a;--muted:#6b665e;--line:#e4e0d8;--accent:#b45309;--chosen:#fef3c7}
@media (prefers-color-scheme:dark){:root{--bg:#1b1a18;--fg:#f1eee8;--muted:#a8a29a;--line:#3a3733;
--accent:#fbbf24;--chosen:#3b2f12}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;max-width:960px;
margin:0 auto;padding:16px}
section{border-top:1px solid var(--line);padding:12px 0}h2 small{color:var(--muted);font-weight:400}
.old{color:var(--muted)}.new{font-size:1.25em;font-weight:700;color:var(--accent)}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid var(--line);padding:4px 6px;
text-align:left;vertical-align:top}tr.chosen{background:var(--chosen)}
pre{white-space:pre-wrap;color:var(--muted)}
</style>"""
