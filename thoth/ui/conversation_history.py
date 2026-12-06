"""The past Conversations the sidebar lists: loading them, opening one,
archiving and deleting, and bringing back the cards one still waits on."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from thoth.conversations import (
    Conversation,
    HistoryJobs,
    HistoryRead,
    LiveConversations,
)
from thoth.engine import PastTurn
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import Requests
from thoth.status import Status, status_of
from thoth.ui.deleting import deleting_dialog
from thoth.ui.engine_link import Hears
from thoth.ui.history_presenter import deleting_view, sidebar_view

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class HistoryHost(Protocol):
    """What the past Conversations read and change of the application, each
    time, as the Conversation on screen and the Engine's ports change."""

    conversation: Conversation
    live: LiveConversations

    def window(self) -> Drawer: ...

    home: Path
    harness: Harness
    log: HarnessLog
    requests: Requests
    hearing: Hears

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def session(self) -> str | None: ...

    @property
    def unread_sessions(self) -> frozenset[str]: ...

    def withdraw_notification(self, id: str) -> None: ...

    def leave(self) -> bool: ...

    def load_history(self) -> None: ...

    def restore_waiting(self, session: str) -> None: ...

    def update_panel(self) -> None: ...

    def update_canvas(self) -> None: ...


class ConversationHistory:
    def __init__(self, host: HistoryHost, jobs: HistoryJobs) -> None:
        self._host = host
        self._jobs = jobs

    def load(self) -> None:
        load = self._jobs.load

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

        self._host.background(load.load, show)

    def statuses(self) -> dict[str, Status]:
        """How each Conversation stands, for the sidebar."""
        host = self._host
        running, unread = host.harness.running, host.unread_sessions
        open_now = host.live.all().items()
        waiting = {s for s, c in open_now if s is not None and c.waits_for_person}
        found = {
            session: status_of(session, running=running, waiting=waiting, unread=unread)
            for session in running | unread | waiting
        }
        return {session: status for session, status in found.items() if status}

    def archive(self, session: str) -> None:
        archive = self._jobs.archive

        def archived(_result: None) -> None:
            self._host.withdraw_notification(session)
            self._host.load_history()

        self._host.background(lambda: archive.archive(session), archived)

    def ask_to_delete(self, session: str, title: str) -> None:
        dialog = deleting_dialog(deleting_view(title))

        def chosen(_dialog: object, response: str) -> None:
            if response != "delete":
                return
            delete, on_screen = self._jobs.delete, session == self._host.session
            self._host.background(
                lambda: delete.delete(session),
                lambda _r: self.deleted(session, on_screen=on_screen),
            )

        dialog.connect("response", chosen)
        dialog.present(self._host.window())

    def deleted(self, session: str, *, on_screen: bool) -> None:
        self._host.live.forget(session)
        self._host.withdraw_notification(session)
        if on_screen:
            self._host.conversation = Conversation()
            self._host.window().clear()
            self._host.window().refresh()
            self._host.update_canvas()
        self._host.load_history()

    def open_past(self, session: str) -> None:
        if session == self._host.session or not self._host.leave():
            return
        self._host.withdraw_notification(session)
        past_open = self._jobs.open
        # Kept by its session so events reach it while resume is under way.
        live = self._host.live.get(session)
        if live is not None:
            self._host.conversation = live
            self._host.window().clear()
            self._host.window().refresh()

        def opened(past: list[PastTurn]) -> None:
            if live is None:
                self._host.conversation = self.restored(session, past)
                self._host.window().clear()
            elif not live.busy and not live.waiting:
                live.restore_records(
                    self._host.log.changes_by_question(session),
                    self._host.log.proposals_by_question(session),
                )
            self._host.window().refresh()
            self._host.load_history()
            self._host.update_canvas()
            self._host.restore_waiting(session)

        self._host.background(lambda: past_open.open(session), opened)

    def restore_waiting(self, session: str) -> None:
        """Bring back the cards of requests and forms the Engine still waits
        on, which a restart of the drawer lost while the Engine kept them."""
        requests, hearing = self._host.requests, self._host.hearing

        def heard() -> None:
            for event in requests.waiting(session):
                hearing.heard(event)

        self._host.background(heard, lambda _result: None)

    def restored(self, session: str, past: list[PastTurn]) -> Conversation:
        """A past Conversation with its tokens and Program cards, which
        the Engine's history does not carry and the log does."""
        log = self._host.log
        conversation = Conversation.restored(
            past,
            tokens_spent=log.tokens_spent(session),
            changes=log.changes_by_question(session),
            proposals=log.proposals_by_question(session),
        )
        conversation.session = session
        conversation.folder = self._host.harness.known_folder(session)
        return conversation
