"""Error hierarchy shared by every layer."""


class ViceCutError(Exception):
    """Base class for all ViceCut errors."""


class DomainError(ViceCutError):
    """A business invariant was violated."""


class ExternalServiceError(ViceCutError):
    """An external system (YouTube, TikTok, LLM, ffmpeg) failed."""


class RenderError(ExternalServiceError):
    """Rendering a clip failed or produced an invalid file."""


class LoginRequiredError(ExternalServiceError):
    """YouTube wants a signed-in session (age-restricted video, bot check). ViceCut never bypasses
    this; the message tells the user about the opt-in cookies setting."""


class PublishError(ExternalServiceError):
    """Publishing to TikTok failed."""


class AuthenticationError(ViceCutError):
    """The caller is not signed in, or the password is wrong."""


class CsrfError(ViceCutError):
    """A state-changing request did not carry the session's CSRF token."""


class RateLimitedError(ViceCutError):
    """Too many failed sign-in attempts; try again in ``retry_after_s`` seconds."""

    def __init__(self, retry_after_s: int) -> None:
        super().__init__(f"too many failed attempts; try again in {retry_after_s} s")
        self.retry_after_s = retry_after_s


class ConfigError(ViceCutError):
    """Configuration is missing or invalid."""


class HookRejectedError(DomainError):
    """A hook candidate breaks the hook policy (length, links, invented quote...)."""


class NoHookCandidateError(DomainError):
    """Nothing usable to build a hook from (no candidates, no transcript)."""


class NotFoundError(ViceCutError):
    """A requested record does not exist (e.g. a clip's saved hook context)."""


class InvalidTransitionError(DomainError):
    """A state machine refused a command in its current state (HTTP 409 at the web edge)."""


class VersionConflictError(DomainError):
    """An optimistic-lock version did not match (HTTP 412 at the web edge)."""
