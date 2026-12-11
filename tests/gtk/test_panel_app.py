"""The App fills the Conversation panel from the Way in and its Conversation."""

from __future__ import annotations

from types import SimpleNamespace

from tests.test_harness import HOME
from thoth.connectors import State
from thoth.context import ContextUse
from thoth.log import Change
from thoth.way_in import PanelRead, WorkspaceLocation

from .test_side_by_side import app


class Panel:
    def __init__(self) -> None:
        self.where: list[tuple[str, str]] = []
        self.connectors: list[dict[str, State]] = []
        self.context: list[object] = []
        self.changes: list[list[tuple[int, str, int]] | str] = []

    def show_where(self, project: str, branch: str) -> None:
        self.where.append((project, branch))

    def show_connectors(self, states: dict[str, State]) -> None:
        self.connectors.append(states)

    def show_context(self, _shared: object, used: int, window: int) -> None:
        self.context.append((used, window))

    def show_no_context(self) -> None:
        self.context.append("nothing")

    def show_changes(
        self, changed: list[tuple[int, str, int]], _on_open: object
    ) -> None:
        self.changes.append(changed)

    def changes_not_shown(self, why: str) -> None:
        self.changes.append(why)


def set_workspace(stand_in, read: PanelRead) -> None:
    stand_in.client.workspace = SimpleNamespace(
        location=lambda *_: read.location, panel=lambda *_: read
    )


def empty_panel() -> PanelRead:
    return PanelRead(WorkspaceLocation(HOME, "Home"), "", {}, None, 0)


def test_the_panel_shows_where_it_runs_its_connectors_context_and_changes() -> None:
    stand_in, _engine = app()
    location = WorkspaceLocation(HOME / "Code" / "timer", "timer")
    set_workspace(
        stand_in,
        PanelRead(
            location,
            "dev",
            {"wiki": State("connected")},
            ContextUse({"questions": 10}, used=5000),
            100_000,
        ),
    )
    stand_in.drawer.conversation_panel = panel = Panel()
    calm = stand_in.conversation.asked("make it calm")
    calm.changes.append(
        Change(
            "Timer: Calmer colours",
            {"action": "revert_commit", "name": "timer", "commit": "abc"},
            "timer",
        )
    )
    stand_in.conversation.asked("what is a theme?")
    stand_in.update_panel()
    assert panel.where[-1] == ("timer", "dev")
    assert panel.connectors == [{"wiki": State("connected")}]
    assert panel.context == [(5000, 100_000)]
    assert panel.changes == [[(0, "make it calm", 1)]]


def test_a_panel_asked_for_before_a_conversation_reopens_is_filled_for_it() -> None:
    stand_in, _engine = app()
    stand_in.drawer.conversation_panel = panel = Panel()
    asked: list[object] = []

    def read(session, _folder):
        asked.append(session)
        return empty_panel()

    stand_in.client.workspace = SimpleNamespace(
        location=lambda *_: empty_panel().location, panel=read
    )

    def reopened_meanwhile(work, done):
        result = work()
        if asked == [None]:
            stand_in.conversation.session = "ses_past"
            stand_in.conversation = stand_in.conversation
        done(result)

    stand_in.background = reopened_meanwhile
    stand_in.update_panel()
    assert asked == [None, "ses_past"]
    assert panel.connectors


def test_a_conversation_with_nothing_asked_clears_the_context_card() -> None:
    stand_in, _engine = app()
    set_workspace(stand_in, empty_panel())
    stand_in.drawer.conversation_panel = panel = Panel()
    stand_in.update_panel()
    assert panel.context == ["nothing"]


def test_the_panel_follows_the_conversation_on_screen_into_its_project() -> None:
    """The history's pass moves a Conversation that made a Program while it
    still answers; the Where card says so at once, not when the answer ends
    (#221)."""
    stand_in, _engine = app()
    del stand_in.load_history
    stand_in.conversation.session, _ = stand_in.harness.ask(None, "build me a timer")
    stand_in.conversation = stand_in.conversation
    stand_in.log.write("changed", session="ses_1", program="pomodoro")
    stand_in.files.directories.add(HOME / "Code" / "pomodoro")
    stand_in.contexts = SimpleNamespace(context_use=lambda _s: None)
    stand_in.drawer.show_history = lambda *_groups: None
    stand_in.drawer.conversation_panel = panel = Panel()
    stand_in.load_history()
    assert panel.where[-1] == ("pomodoro", "")


def test_a_question_with_nothing_to_show_is_not_listed_on_the_changes_card() -> None:
    """Making a Program, or a Theme, has no commit of its own to open; the
    card lists only what the Changes tab can show (#219)."""
    stand_in, _engine = app()
    set_workspace(stand_in, empty_panel())
    stand_in.drawer.conversation_panel = panel = Panel()
    made = stand_in.conversation.asked("build me a habit tracker")
    made.changes.append(
        Change(
            "Made Daily Habits",
            {"action": "trash_program", "name": "daily-habits"},
            "daily-habits",
        )
    )
    stand_in.update_panel()
    assert panel.changes == [[]]


def test_the_changes_card_counts_what_the_changes_tab_shows() -> None:
    """A theme applied beside a commit is no second change on the tab."""
    stand_in, _engine = app()
    set_workspace(stand_in, empty_panel())
    stand_in.drawer.conversation_panel = panel = Panel()
    calm = stand_in.conversation.asked("make it calm")
    calm.changes += [
        Change("Applied Nord", None),
        Change(
            "Timer: Calmer colours",
            {"action": "revert_commit", "name": "timer", "commit": "abc"},
            "timer",
        ),
    ]
    stand_in.update_panel()
    assert panel.changes == [[(0, "make it calm", 1)]]


def test_the_panel_says_why_an_engine_shows_no_changes() -> None:
    from thoth.engine import Abilities
    from thoth.ui.engine_limits import SHOW_CHANGES

    stand_in, _engine = app()
    set_workspace(stand_in, empty_panel())
    stand_in.drawer.conversation_panel = panel = Panel()
    stand_in.conversation.abilities = Abilities(show_changes=False)
    stand_in.update_panel()
    assert panel.changes == [SHOW_CHANGES]
