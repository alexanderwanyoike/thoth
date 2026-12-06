from collections.abc import Callable
from threading import current_thread, main_thread

from gi.repository import Gio, GLib

from thoth.conversations import Notice


class WindowNotices:
    """The notice port's adapter while the window and service are one process."""

    def __init__(
        self,
        send: Callable[[str, Gio.Notification], None],
        withdraw: Callable[[str], None],
    ) -> None:
        self._send = send
        self._withdraw = withdraw

    def send(self, session: str, notice: Notice) -> None:
        notification = Gio.Notification.new(notice.title)
        notification.set_body(notice.body)
        notification.set_default_action_and_target(
            "app.open-conversation", GLib.Variant("s", session)
        )
        self._send(session, notification)

    def withdraw(self, session: str) -> None:
        if current_thread() is main_thread():
            self._withdraw(session)
        else:
            GLib.idle_add(self._withdraw, session)
