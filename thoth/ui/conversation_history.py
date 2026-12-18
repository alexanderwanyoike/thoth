"""The past Conversations the sidebar lists: loading them, opening one,
archiving and deleting."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from thoth.conversations import (
    Conversation,
    HistoryRead,
    SavedProjects,
)
from thoth.status import Status
from thoth.ui.deleting import deleting_dialog
from thoth.ui.history_presenter import deleting_view, sidebar_view
from thoth.ui.new_project import folder_chooser, new_project_dialog
from thoth.ui.sidebar_folds import SidebarFolds
from thoth.way_in import Client

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class HistoryHost(Protocol):
    """What the past Conversations read and change of the application, each
    time, as the Conversation on screen and the Engine's ports change."""

    conversation: Conversation

    def window(self) -> Drawer: ...

    home: Path
    folds: SidebarFolds

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def session(self) -> str | None: ...

    def leave(self) -> bool: ...

    def load_history(self) -> None: ...

    def update_panel(self) -> None: ...

    def update_canvas(self) -> None: ...


class ConversationHistory:
    def __init__(self, host: HistoryHost, client: Client) -> None:
        self._host = host
        self._client = client
        self._read = HistoryRead([], frozenset())
        self._statuses: dict[str, Status] = {}
        self._reveal: str | None = None
        self._opening = 0

    def load(self) -> None:
        def show(read: HistoryRead) -> None:
            self._read = read
            self._statuses = self.statuses()
            if self._reveal is not None:
                self._unfold(self._reveal)
                self._reveal = None
            self._show()
            if self._host.session in read.moved:
                self._host.update_panel()

        self._host.background(self._client.load_history, show)

    @property
    def projects(self) -> SavedProjects:
        return self._read.projects

    def _show(self) -> None:
        self._host.window().show_history(
            sidebar_view(
                self._read,
                self._host.home,
                current=self._host.session,
                statuses=self._statuses,
                folded=self._host.folds.folders,
            )
        )

    def toggle(self, folder: Path | None) -> None:
        self._host.folds.toggle(folder or self._host.home)
        self._show()

    def _unfold(self, session: str) -> bool:
        for past in self._read.pasts:
            if past.session == session and past.directory in self._host.folds.folders:
                self._host.folds.toggle(past.directory)
                return True
        return False

    def statuses(self) -> dict[str, Status]:
        return self._client.history_statuses()

    def archive(self, session: str) -> None:
        def archived(_result: None) -> None:
            self._host.load_history()

        self._host.background(lambda: self._client.archive(session), archived)

    def ask_to_create_project(
        self, then: Callable[[Path], object] | None = None
    ) -> None:
        """The New project dialog; ``then`` is given the new Project's
        folder once it is saved."""
        asked_from = self._host.conversation

        def still_there(folder: Path) -> None:
            if then is None or self._host.conversation is not asked_from:
                return
            if not asked_from.begun:
                then(folder)

        window = self._host.window()
        new_project_dialog(
            folder_chooser(window),
            lambda name, folder: self.create_project(name, folder, still_there),
            home=self._host.home,
        ).present(window)

    def create_project(
        self, name: str, folder: Path, then: Callable[[Path], object] | None = None
    ) -> None:
        def created(_result: None) -> None:
            if then is not None:
                then(folder)
            self._host.load_history()

        self._host.background(
            lambda: self._client.create_project(name, str(folder)), created
        )

    def remove_project(self, folder: Path) -> None:
        self._host.background(
            lambda: self._client.remove_project(str(folder)),
            lambda _r: self._host.load_history(),
        )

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
        if on_screen and self._host.session == session:
            self._host.conversation = Conversation()
            self._host.window().clear()
            self._host.window().refresh()
            self._host.update_canvas()
        self._host.load_history()

    def open_past(self, session: str) -> None:
        if session == self._host.session:
            if self._unfold(session):
                self._show()
            return
        if not self._host.leave():
            return
        self._opening += 1
        token = self._opening
        # Kept by its session so events reach it while resume is under way.
        live = self._client.conversation(session)
        if live is not None:
            self._host.conversation = live
            self._host.window().refresh()

        def opened(past: Conversation) -> None:
            if token != self._opening:
                return
            if live is None:
                self._host.conversation = past
            self._host.window().refresh()
            self._reveal = session
            self._host.load_history()
            self._host.update_canvas()

        self._host.background(lambda: self._client.open_past(session), opened)
