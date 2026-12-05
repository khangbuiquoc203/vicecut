"""The first-run setup wizard: its steps and how far the user got (kept on the server)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from vicecut.domain.errors import DomainError


class SetupStep(StrEnum):
    """In wizard order."""

    WELCOME = "welcome"
    SYSTEM = "system"
    MODELS = "models"
    PUBLISHING = "publishing"
    STREAMERS = "streamers"
    TEST_RUN = "test_run"


STEPS = tuple(SetupStep)


@dataclass(frozen=True, slots=True)
class SetupProgress:
    step: SetupStep = SetupStep.WELCOME
    completed: bool = False

    def move_to(self, step: SetupStep) -> SetupProgress:
        if self.completed:
            raise DomainError("setup is already completed; reopen it first")
        return replace(self, step=step)

    def complete(self) -> SetupProgress:
        return replace(self, step=SetupStep.TEST_RUN, completed=True)

    def reopen(self) -> SetupProgress:
        return SetupProgress()
