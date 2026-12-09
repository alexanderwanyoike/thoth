class ScreenPresence:
    """The Conversations that Screens show, separate from their visibility."""

    def __init__(self) -> None:
        self._screens: dict[str, tuple[str | None, bool]] = {}

    def show(self, screen: str, session: str | None, *, visible: bool) -> None:
        if session is None:
            self._screens.pop(screen, None)
        else:
            self._screens[screen] = (session, visible)

    def looking(self, session: str) -> bool:
        return any(
            shown == session and visible for shown, visible in self._screens.values()
        )
