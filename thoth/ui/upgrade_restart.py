"""Release an idle Screen so its entry point can load the upgraded code."""

from collections.abc import Iterable
from typing import Protocol

from thoth.conversations import Conversation
from thoth.restart import UPGRADE_POLL as UPGRADE_POLL, RestartWhenIdle
from thoth.upgraded import Upgraded as Upgraded


class RestartHost(Protocol):
    """The local Screen state that would be lost in a restart."""

    conversation: Conversation

    @property
    def drawer_open(self) -> bool: ...

    @property
    def local_work_pending(self) -> bool: ...

    @property
    def service_reached(self) -> bool: ...

    def quit(self) -> None: ...


class UpgradeRestart:
    def __init__(self, host: RestartHost, upgrades: Iterable[Upgraded]) -> None:
        self._host = host
        self.restarting = False
        self._restart = RestartWhenIdle(upgrades, self._in_use, self._quit)

    def _quit(self) -> None:
        self.restarting = True
        self._host.quit()

    def check(self) -> bool:
        return self._restart.check()

    def _in_use(self) -> bool:
        host = self._host
        # The service restarts onto the new code once its work ends; the
        # Screen follows when the old service no longer takes it.
        return (
            host.drawer_open
            or host.local_work_pending
            or host.service_reached
            or (host.conversation.session is None and host.conversation.busy)
        )
