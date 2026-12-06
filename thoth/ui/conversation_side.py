"""What sits beside the Conversation: the panel of where it runs, its
changes, connectors and context window, and the Canvas of its Programs.
What needs the Engine or git is gathered off the main loop."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from osiris.platform import CommandRunner

from thoth.connectors import State as ConnectorState
from thoth.context import ContextUse, slices
from thoth.conversations import Contexts, Conversation
from thoth.history import project_program
from thoth.log import HarnessLog
from thoth.programs import Program, ProgramCatalog
from thoth.settings import Models
from thoth.titles import title_of
from thoth.tools import Servers
from thoth.ui.question_changes import QuestionChanges
from thoth.ui.tool_work import ConnectorWork
from thoth.way_in import AccountsClient
from thoth.where import branch, project_name

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


#: What the panel gathers off the main loop: the branch checked out, each
#: connector's state, what fills the context window and its size.
type Gathered = tuple[str, dict[str, ConnectorState], ContextUse | None, int]


class SideHost(Protocol):
    """What the panel and the Canvas read of the application, each time,
    as the Engine's ports change on each connect."""

    drawer: Drawer | None
    conversation: Conversation

    @property
    def directory(self) -> Path: ...

    home: Path

    @property
    def models(self) -> Models: ...

    servers: Servers
    contexts: Contexts

    @property
    def accounts(self) -> AccountsClient: ...

    connector_jobs: ConnectorWork
    runner: CommandRunner
    log: HarnessLog
    question_changes: QuestionChanges

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def session(self) -> str | None: ...

    def programs(self) -> ProgramCatalog: ...

    def refresh_offers(self) -> None: ...

    def update_panel(self) -> None: ...


class ConversationSide:
    def __init__(self, host: SideHost) -> None:
        self._host = host

    def update_panel(self) -> None:
        """Fill the Conversation panel: what is known at once now, what needs
        the Engine or git when it comes back."""
        if self._host.drawer is None:
            return
        panel, conversation = (
            self._host.drawer.conversation_panel,
            self._host.conversation,
        )
        directory, session = self._host.directory, self._host.session
        project = project_name(directory, self._host.home)
        model = conversation.model or self._host.models.default
        turns = conversation.turns
        panel.show_where(project, "")
        panel.show_changes(
            [
                (at, title_of(turn.question), len(turn.commits))
                for at, turn in enumerate(turns)
                if turn.commits
            ],
            lambda at: self._host.question_changes.show_changes(turns[at]),
        )
        servers, contexts, accounts = (
            self._host.servers,
            self._host.contexts,
            self._host.accounts,
        )
        connector_jobs = self._host.connector_jobs

        def gather() -> Gathered:
            states = connector_jobs.states(servers, directory)
            use = contexts.context_use(session) if session else None
            window = (
                next((m.context for m in accounts.models() if m.ref == model), 0)
                if model and use
                else 0
            )
            return (
                branch(self._host.runner, directory),
                states,
                use,
                window,
            )

        def found(gathered: Gathered) -> None:
            if self._host.session != session:
                # Another Conversation came on screen meanwhile, such as one
                # reopening: fill the panel for that one instead.
                self._host.update_panel()
                return
            checked_out, states, use, window = gathered
            panel.show_where(project, checked_out)
            panel.show_connectors(states)
            if use is not None and window:
                panel.show_context(
                    slices(use.sizes, use.used, window), use.used, window
                )
            else:
                panel.show_no_context()

        self._host.background(gather, found)

    def update_canvas(self) -> None:
        # The panel follows the Conversation while it is on screen.
        if (
            self._host.drawer is not None
            and self._host.drawer.conversation_panel.get_mapped()
        ):
            self._host.update_panel()
        # The picker lists what is where the Conversation runs, which changes
        # whenever its Canvas does.
        self._host.refresh_offers()
        # What this run changed, and what the Conversation changed before, as
        # the log has it: a reopened Conversation brings its Canvas back.
        earlier = (
            self._host.log.programs_of(self._host.session) if self._host.session else []
        )
        # A Conversation in a Program's Project is about that Program first.
        here = project_program(self._host.directory, self._host.home)
        names = list(
            dict.fromkeys(
                [*([here] if here else []), *earlier, *self._host.conversation.programs]
            )
        )
        programs = self._host.programs()

        def gather() -> list[tuple[Program, list[Path]]]:
            known = {p.name: p for p in programs.programs()}
            return [
                (known[name], programs.files(name)) for name in names if name in known
            ]

        # Gathered off the main loop: by the time it is back another
        # Conversation may be on screen, and its Canvas is not this one.
        session = self._host.session

        def show(found: list[tuple[Program, list[Path]]]) -> None:
            drawer = self._host.drawer
            if self._host.session == session and drawer is not None:
                drawer.show_canvas(found, session)

        self._host.background(gather, show)
