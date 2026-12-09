from collections.abc import Callable

type Presence = Callable[[str, str | None, bool], bool]


class ScreenSubscriptions:
    def __init__(
        self,
        presence: Presence,
        snapshot: Callable[[str, str, bool], None],
        history_changed: Callable[[str], None],
    ) -> None:
        self._presence = presence
        self._snapshot = snapshot
        self._history_changed = history_changed
        self._active: set[str] = set()
        self._shown: dict[str, str] = {}

    def connected(self, screen: str) -> None:
        self._active.add(screen)

    def disconnected(self, screen: str) -> None:
        self._active.discard(screen)
        self._shown.pop(screen, None)
        self._presence(screen, None, False)

    def show(self, screen: str, session: str | None, visible: bool) -> bool:
        if screen not in self._active:
            return False
        if session is None:
            self._shown.pop(screen, None)
        else:
            self._shown[screen] = session
        changed = self._presence(screen, session, visible)
        if session is not None:
            self._snapshot(screen, session, visible)
            if changed:
                self._history_changed(session)
        return changed

    def following(self, session: str) -> frozenset[str]:
        return frozenset(
            screen for screen, shown in self._shown.items() if shown == session
        )
