"""The AI writers built from the settings: the hook writer and the subtitle reviewer."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.hook_writer import (
    HookPrompts,
    HookWriterConfig,
    HookWriterSettings,
    LlmHookWriter,
)
from vicecut.adapters.llm.subtitle_editor import (
    LlmSubtitleEditor,
    NullSubtitleEditor,
    SubtitleEditSettings,
)
from vicecut.application.hooks import FallbackHookWriter, HeuristicHookWriter
from vicecut.application.ports import HookWriter, SubtitleEditor
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.hook_heuristics import QuoteHeuristic
from vicecut.domain.hook_policy import HookPolicy
from vicecut.domain.hooks import HookStrategy


def hook_policy(s: AppSettings) -> HookPolicy:
    return HookPolicy(
        max_chars=s.ai.hook_max_chars,
        max_chars_per_line=s.ai.hook_max_chars // 2 + 1,
        banned_terms=s.ai.hook_banned_terms,
        min_quote_similarity=s.ai.hook_min_quote_similarity,
    )


def llm_hook_writer(
    s: AppSettings,
    llm_parts: tuple[UrllibHttpClient, LlmSettings, HookPolicy],
    prompt_dir: str,
) -> HookWriter:
    http, llm, policy = llm_parts
    heuristic = HeuristicHookWriter(QuoteHeuristic(), policy)
    if s.ai.judge_provider != "llm":
        return heuristic
    settings = HookWriterSettings(
        HookStrategy(s.ai.hook_strategy),
        s.ai.hook_candidates,
        s.ai.hook_generate_temperature,
        s.ai.hook_select_temperature,
    )
    prompts = HookPrompts.load(Path(prompt_dir) if prompt_dir else None)
    model = dataclasses.replace(llm, model=s.ai.hook_model or llm.model)
    primary = LlmHookWriter(http, model, policy, HookWriterConfig(settings, prompts))
    return FallbackHookWriter(primary, heuristic)


def llm_subtitle_editor(s: AppSettings, http: UrllibHttpClient, llm: LlmSettings) -> SubtitleEditor:
    if not s.ai.subtitle_ai_review:
        return NullSubtitleEditor()
    model = dataclasses.replace(llm, model=s.ai.subtitle_model or llm.model)
    return LlmSubtitleEditor(http, model, SubtitleEditSettings(2 * s.render.max_line_chars))
