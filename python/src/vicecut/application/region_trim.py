"""Where a clip starts and ends inside a downloaded region: the AI proposes, the domain decides."""

from __future__ import annotations

from vicecut.application.ports.moments import ClipTrimmer, RegionContext, TrimRequest
from vicecut.application.progress import TRIMMING, current_progress, video_time
from vicecut.application.step_times import timed
from vicecut.domain.clip_trim import Trim, resolve_trim
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import MomentCandidate, Transcript


def choose_trim(
    trimmer: ClipTrimmer | None,
    candidate: MomentCandidate,
    transcript: Transcript,
    context: RegionContext,
) -> Trim:
    """The AI's cut when it is usable (``domain.clip_trim.resolve_trim``), else a window around
    the peak. Every decision is written to the job log."""
    progress = current_progress()
    progress.enter(TRIMMING, "Asking the AI where the clip starts and ends")
    proposal = None
    if context.ai_trim and trimmer is not None:
        request = TrimRequest(
            candidate.stream, transcript, candidate.window.duration, candidate.spike_offset_s,
            context.limits, candidate.chat_lines, context.sources,
        )  # fmt: skip
        try:
            with timed("AI trim"):
                proposal = trimmer.propose(request)
        except ExternalServiceError as exc:
            progress.note(f"The AI could not choose the cut ({str(exc)[:80]}): using the peak")
    trim = resolve_trim(
        proposal, candidate.window.duration, candidate.spike_offset_s,
        transcript.words, context.limits,
    )  # fmt: skip
    if proposal is not None and trim.origin != "ai":
        progress.note(
            f"The AI's cut {proposal[0]:.0f}-{proposal[1]:.0f} s was not usable "
            f"(region is {candidate.window.duration:.0f} s): using the peak"
        )
    progress.note(
        f"Clip {video_time(trim.start_s)}-{video_time(trim.end_s)} in the region ({trim.origin})"
    )
    return trim
