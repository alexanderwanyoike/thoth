from collections.abc import Callable, Iterable

from thoth.upgraded import Upgraded

UPGRADE_POLL = 10


class RestartWhenIdle:
    def __init__(
        self,
        upgrades: Iterable[Upgraded],
        in_use: Callable[[], bool],
        quit: Callable[[], None],
    ) -> None:
        self._upgrades = tuple(upgrades)
        self._in_use = in_use
        self._quit = quit

    def check(self) -> bool:
        in_use = self._in_use()
        if any(each.restart_due(in_use=in_use) for each in self._upgrades):
            self._quit()
            return False
        return True
