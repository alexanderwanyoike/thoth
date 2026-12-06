"""Quitting onto upgraded code once nothing is under way, so D-Bus starts
the new code on the next Super+A."""

from collections.abc import Iterable
from typing import Protocol

from gi.repository import GLib

from thoth.conversations import Conversation
from thoth.ui.program_work import ProgramWork

#: Seconds between looks at whether Osiris or Thoth was upgraded under the window.
UPGRADE_POLL = 10


class Upgraded(Protocol):
    """An upgrade of Osiris or Thoth that may have landed under the window."""

    def restart_due(self, *, in_use: bool) -> bool: ...


class RestartHost(Protocol):
    """What the restart reads of the application to tell whether it is in
    use, each time it looks."""

    conversation: Conversation

    @property
    def backgrounded(self) -> dict[str, Conversation]: ...

    program_jobs: ProgramWork

    @property
    def drawer_open(self) -> bool: ...

    def quit(self) -> None: ...


class UpgradeRestart:
    def __init__(self, host: RestartHost, upgrades: Iterable[Upgraded]) -> None:
        self._host = host
        self._upgrades = tuple(upgrades)

    def check(self) -> bool:
        """Quit once Osiris or Thoth is upgraded under the window and nothing
        is under way."""
        host = self._host
        in_use = (
            host.drawer_open
            or host.conversation.busy
            or bool(host.backgrounded)
            or host.program_jobs.any_busy()
        )
        if not any(each.restart_due(in_use=in_use) for each in self._upgrades):
            return GLib.SOURCE_CONTINUE
        host.quit()
        return GLib.SOURCE_REMOVE
