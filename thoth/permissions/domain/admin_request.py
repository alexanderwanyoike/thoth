"""What an asking sudo will run, and as whom."""

from __future__ import annotations

import shlex
from dataclasses import dataclass
from math import ceil

from thoth.permissions.domain.command_kind import Kind, kind_of


@dataclass(frozen=True)
class AdminRequest:
    """What an asking sudo will run, and as whom."""

    command: tuple[str, ...]
    user: str = "root"
    #: Run through the target user's shell, as ``sudo -s`` and ``-i`` do.
    shell: bool = False
    #: The deadline on the box's monotonic clock.
    expires_at: float | None = None
    request_id: str | None = None

    @property
    def kind(self) -> Kind:
        return Kind.SHELL if self.shell else kind_of(self.command)

    @property
    def shown(self) -> str:
        if self.command:
            return shlex.join(self.command)
        if self.shell:
            return "an interactive shell"
        return "nothing: sudo only checks the password"

    @property
    def note(self) -> str | None:
        """What the person should know beyond the command itself."""
        if self.kind is Kind.SHELL:
            return f"A shell command, shown in full: all of it runs as {self.user}."
        if self.kind is Kind.SCRIPT:
            return "Runs a script; its contents are not shown."
        return None


def minutes_left(expires_at: float | None, now: float) -> int:
    return 0 if expires_at is None else max(0, ceil((expires_at - now) / 60))
