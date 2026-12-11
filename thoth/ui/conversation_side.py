"""Draw the Conversation panel and its Canvas from the client."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from thoth.context import slices
from thoth.conversations import Conversation
from thoth.programs import Program
from thoth.titles import title_of
from thoth.ui.engine_limits import SHOW_CHANGES
from thoth.ui.question_changes import QuestionChanges
from thoth.way_in import Client, PanelRead

if TYPE_CHECKING:
    from thoth.ui.drawer import Drawer


class SideHost(Protocol):
    drawer: Drawer | None
    conversation: Conversation
    client: Client
    question_changes: QuestionChanges

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def session(self) -> str | None: ...

    def refresh_offers(self) -> None: ...

    def update_panel(self) -> None: ...


class ConversationSide:
    def __init__(self, host: SideHost) -> None:
        self._host = host

    def update_panel(self) -> None:
        if self._host.drawer is None:
            return
        panel, conversation = (
            self._host.drawer.conversation_panel,
            self._host.conversation,
        )
        session, folder = self._host.session, conversation.folder
        workspace = self._host.client.workspace
        location = workspace.location(session, folder)
        turns = conversation.turns
        panel.show_where(location.project, "")
        if not conversation.abilities.show_changes:
            panel.changes_not_shown(SHOW_CHANGES)
        else:
            panel.show_changes(
                [
                    (at, title_of(turn.question), len(turn.commits))
                    for at, turn in enumerate(turns)
                    if turn.commits
                ],
                lambda at: self._host.question_changes.show_changes(turns[at]),
            )

        def found(read: PanelRead) -> None:
            if self._host.session != session:
                self._host.update_panel()
                return
            panel.show_where(read.location.project, read.branch)
            panel.show_connectors(read.connectors)
            if read.context is not None and read.window:
                panel.show_context(
                    slices(read.context.sizes, read.context.used, read.window),
                    read.context.used,
                    read.window,
                )
            else:
                panel.show_no_context()

        self._host.background(lambda: workspace.panel(session, folder), found)

    def update_canvas(self) -> None:
        if (
            self._host.drawer is not None
            and self._host.drawer.conversation_panel.get_mapped()
        ):
            self._host.update_panel()
        self._host.refresh_offers()
        session, folder = self._host.session, self._host.conversation.folder
        workspace = self._host.client.workspace

        def show(found: list[tuple[Program, list[Path]]]) -> None:
            drawer = self._host.drawer
            if self._host.session == session and drawer is not None:
                drawer.show_canvas(found, session)

        self._host.background(lambda: workspace.canvas(session, folder), show)
