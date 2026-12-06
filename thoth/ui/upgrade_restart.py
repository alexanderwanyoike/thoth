"""Quitting onto upgraded code once nothing is under way, so D-Bus starts
the new code on the next Super+A."""

from collections.abc import Iterable
from typing import Protocol

from thoth.conversations import Conversation
from thoth.restart import UPGRADE_POLL as UPGRADE_POLL, RestartWhenIdle
from thoth.upgraded import Upgraded as Upgraded
from thoth.way_in import Client


class RestartHost(Protocol):
    """What the restart reads of the application to tell whether it is in
    use, each time it looks."""

    conversation: Conversation

    @property
    def backgrounded(self) -> dict[str, Conversation]: ...

    client: Client

    @property
    def drawer_open(self) -> bool: ...

    def quit(self) -> None: ...


class UpgradeRestart:
    def __init__(self, host: RestartHost, upgrades: Iterable[Upgraded]) -> None:
        self._host = host
        self._restart = RestartWhenIdle(upgrades, self._in_use, lambda: host.quit())

    def check(self) -> bool:
        return self._restart.check()

    def _in_use(self) -> bool:
        host = self._host
        return (
            host.drawer_open
            or host.conversation.busy
            or bool(host.backgrounded)
            or host.client.programs.any_busy()
        )
