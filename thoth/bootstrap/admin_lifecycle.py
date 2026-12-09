from collections.abc import Callable

from gi.repository import GLib

from thoth.conversations import AdminClosed, AdminOpened, Change
from thoth.way_in import Client


class AdminLifecycle:
    def __init__(self, client: Client, open_window: Callable[[str], None]) -> None:
        self._client = client
        self._open_window = open_window
        self._timers: dict[str, int] = {}
        client.subscribe_changes(self.changed)

    def changed(self, change: Change) -> None:
        if isinstance(change, AdminOpened):
            session = change.session
            self._stop(session)
            self._timers[session] = GLib.timeout_add_seconds(
                1, lambda: not self._client.cards.expire_admin(session)
            )
            self._open_window(session)
        elif isinstance(change, AdminClosed):
            self._stop(change.session)

    def _stop(self, session: str) -> None:
        if (source := self._timers.pop(session, None)) is not None:
            GLib.source_remove(source)

    def close(self) -> None:
        for session in tuple(self._timers):
            self._stop(session)
