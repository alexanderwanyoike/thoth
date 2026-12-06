"""The past Conversations the sidebar lists: loading them, opening one,
archiving and deleting, and bringing back the cards one still waits on."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from thoth.conversations import (
    Conversation,
    HistoryRead,
)
from thoth.permissions import Requests
from thoth.status import Status
from thoth.ui.deleting import deleting_dialog
from thoth.ui.engine_link import Hears
from thoth.ui.history_presenter import deleting_view, sidebar_view
from thoth.way_in import HistoryClient

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class HistoryHost(Protocol):
    """What the past Conversations read and change of the application, each
    time, as the Conversation on screen and the Engine's ports change."""

    conversation: Conversation

    def window(self) -> Drawer: ...

    home: Path
    requests: Requests
    hearing: Hears

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def session(self) -> str | None: ...

    def leave(self) -> bool: ...

    def load_history(self) -> None: ...

    def restore_waiting(self, session: str) -> None: ...

    def update_panel(self) -> None: ...

    def update_canvas(self) -> None: ...


class ConversationHistory:
    def __init__(self, host: HistoryHost, client: HistoryClient) -> None:
        self._host = host
        self._client = client

    def load(self) -> None:
        def show(read: HistoryRead) -> None:
            self._host.window().show_history(
                sidebar_view(
                    read.pasts,
                    self._host.home,
                    current=self._host.session,
                    statuses=self.statuses(),
                )
            )
            if self._host.session in read.moved:
                self._host.update_panel()

        self._host.background(self._client.load_history, show)

    def statuses(self) -> dict[str, Status]:
        return self._client.history_statuses()

    def archive(self, session: str) -> None:
        def archived(_result: None) -> None:
            self._host.load_history()

        self._host.background(lambda: self._client.archive(session), archived)

    def ask_to_delete(self, session: str, title: str) -> None:
        dialog = deleting_dialog(deleting_view(title))

        def chosen(_dialog: object, response: str) -> None:
            if response != "delete":
                return
            on_screen = session == self._host.session
            self._host.background(
                lambda: self._client.delete(session),
                lambda _r: self.deleted(session, on_screen=on_screen),
            )

        dialog.connect("response", chosen)
        dialog.present(self._host.window())

    def deleted(self, session: str, *, on_screen: bool) -> None:
        self._client.forget(session)
        if on_screen:
            self._host.conversation = Conversation()
            self._host.window().clear()
            self._host.window().refresh()
            self._host.update_canvas()
        self._host.load_history()

    def open_past(self, session: str) -> None:
        if session == self._host.session or not self._host.leave():
            return
        # Kept by its session so events reach it while resume is under way.
        live = self._client.conversation(session)
        if live is not None:
            self._host.conversation = live
            self._host.window().clear()
            self._host.window().refresh()

        def opened(past: Conversation) -> None:
            if live is None:
                self._host.conversation = past
                self._host.window().clear()
            else:
                self._client.refresh_records(session)
            self._host.window().refresh()
            self._host.load_history()
            self._host.update_canvas()
            self._host.restore_waiting(session)

        self._host.background(lambda: self._client.open_past(session), opened)

    def restore_waiting(self, session: str) -> None:
        """Bring back the cards of requests and forms the Engine still waits
        on, which a restart of the drawer lost while the Engine kept them."""
        requests, hearing = self._host.requests, self._host.hearing

        def heard() -> None:
            for event in requests.waiting(session):
                hearing.heard(event)

        self._host.background(heard, lambda _result: None)
