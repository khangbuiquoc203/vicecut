"""Use-case step shared by clip production and context rebuilding: speech → final subtitles."""

from __future__ import annotations

from pathlib import Path

from vicecut.application.ports import SubtitleEditor, Transcriber
from vicecut.domain.models import Transcript
from vicecut.domain.profanity import ProfanityFilter


class SubtitlePipeline:
    """Transcribe → AI review (fix + lines by meaning) → deterministic profanity masking.

    The masking runs after the AI, so a word the model missed (or a model that is off) never
    reaches the screen unmasked. ``profanity=None`` disables masking.
    """

    def __init__(
        self,
        transcriber: Transcriber,
        editor: SubtitleEditor,
        profanity: ProfanityFilter | None,
    ) -> None:
        self._transcriber = transcriber
        self._editor = editor
        self._profanity = profanity

    def run(self, source: Path, context: str) -> Transcript:
        """``context``: channel and stream title, to spell names and slang right."""
        return self.finish(self.transcribe(source, context), context)

    def transcribe(self, source: Path, context: str) -> Transcript:
        """Speech recognition only (Whisper, voice isolation): no language model involved."""
        return self._transcriber.transcribe(source, context)

    def finish(self, transcript: Transcript, context: str) -> Transcript:
        """AI review, then masking. Split from ``transcribe`` so several clips can be reviewed
        one after the other while the review model stays loaded."""
        edited = self._editor.edit(transcript, context)
        return self._profanity.censor_transcript(edited) if self._profanity else edited
