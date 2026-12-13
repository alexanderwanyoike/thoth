"""What the sidebar shows of the history, decided without GTK."""

from __future__ import annotations

from pathlib import Path

from thoth.accounts import ModelInfo
from thoth.conversations import HistoryRead, SavedProjects
from thoth.engine import ModelRef, Past
from thoth.model_menu import KnownModels
from thoth.status import Status
from thoth.ui.history_presenter import (
    ConversationRow,
    DeletingView,
    NewProject,
    ProjectRow,
    SidebarView,
    deleting_view,
    sidebar_view,
)

HOME = Path("/home/tester")
POMODORO = HOME / "Code" / "pomodoro"
TIMER = Past("ses_timer", "Build a pomodoro timer", POMODORO, 30)
THEME = Past("ses_theme", "Make me a calm theme", HOME, 20)
BLANK = Past("ses_blank", "", HOME, 10)


def test_maker_follows_the_model_id_and_the_name_uses_the_matching_provider() -> None:
    model = ModelRef("relay", "gpt-5")
    past = Past("session", "Theme", HOME, 1, model)
    row = sidebar_view(
        HistoryRead([past], frozenset(), SavedProjects()),
        HOME,
        current=None,
        statuses={},
    ).loose[0]
    assert row.model_details(KnownModels()) == ("gpt-5", "openai")
    known = KnownModels((ModelInfo(model, "GPT 5"),))
    assert row.model_details(known) == ("GPT 5", "openai")


def test_folding_keeps_the_headings_but_hides_both_groups_contents() -> None:
    view = sidebar_view(
        HistoryRead([TIMER, THEME], frozenset(), SavedProjects()),
        HOME,
        current=None,
        statuses={},
        folded={POMODORO, HOME},
    )
    assert view.projects[0].folded and not view.projects[0].conversations
    assert view.loose_folded and not view.loose


def test_only_folded_headings_report_their_own_most_urgent_status() -> None:
    pause = Past("pause", "Pause", POMODORO, 5)
    pasts = [TIMER, pause, BLANK, THEME]
    statuses = {
        TIMER.session: Status.WORKING,
        pause.session: Status.WAITING,
        BLANK.session: Status.DONE,
        THEME.session: Status.WORKING,
    }
    folded = sidebar_view(
        HistoryRead(pasts, frozenset(), SavedProjects()),
        HOME,
        current=None,
        statuses=statuses,
        folded={HOME, POMODORO},
    )
    assert folded.projects[0].status is Status.WAITING
    assert folded.loose_status is Status.WORKING
    expanded = sidebar_view(
        HistoryRead(pasts, frozenset(), SavedProjects()),
        HOME,
        current=None,
        statuses=statuses,
    )
    assert expanded.projects[0].status is None
    assert expanded.loose_status is None


def test_projects_come_first_with_their_conversations_then_the_rest() -> None:
    view = sidebar_view(
        HistoryRead([TIMER, THEME], frozenset(), SavedProjects()),
        HOME,
        current=None,
        statuses={},
    )

    assert view == SidebarView(
        projects=(
            ProjectRow(
                "pomodoro",
                POMODORO,
                (ConversationRow("ses_timer", "Build a pomodoro timer"),),
            ),
        ),
        loose=(ConversationRow("ses_theme", "Make me a calm theme"),),
    )


def test_a_conversation_with_no_title_is_untitled() -> None:
    view = sidebar_view(
        HistoryRead([BLANK], frozenset(), SavedProjects()),
        HOME,
        current=None,
        statuses={},
    )

    assert view.loose == (ConversationRow("ses_blank", "Untitled"),)


def test_each_conversation_says_how_it_stands_and_which_is_on_screen() -> None:
    view = sidebar_view(
        HistoryRead([THEME, BLANK], frozenset(), SavedProjects()),
        HOME,
        current="ses_theme",
        statuses={"ses_theme": Status.WAITING, "ses_blank": Status.DONE},
    )

    assert view.loose == (
        ConversationRow(
            "ses_theme", "Make me a calm theme", Status.WAITING, current=True
        ),
        ConversationRow("ses_blank", "Untitled", Status.DONE, unread=True),
    )


def test_deleting_asks_first_and_says_what_stays_done() -> None:
    assert deleting_view("Make me a calm theme") == DeletingView(
        heading="Delete \u201cMake me a calm theme\u201d?",
        body=(
            "This erases the conversation from opencode and from Osiris, "
            "and cannot be undone. What it did stays done: a Theme "
            "applied or a Program made is not removed."
        ),
        confirm="Delete",
    )


def test_choosing_a_folder_fills_a_blank_name_with_the_folders_name() -> None:
    assert NewProject().with_folder(POMODORO) == NewProject("pomodoro", POMODORO)


def test_choosing_another_folder_replaces_a_name_filled_from_the_first() -> None:
    timer = HOME / "Code" / "timer"

    chosen = NewProject().with_folder(POMODORO).with_folder(timer)

    assert chosen == NewProject("timer", timer)


def test_choosing_a_folder_keeps_a_name_the_person_typed() -> None:
    assert NewProject("Timer").with_folder(POMODORO) == NewProject("Timer", POMODORO)


def test_create_is_off_until_a_folder_is_chosen() -> None:
    assert not NewProject("Timer").can_create
    assert NewProject("Timer").with_folder(POMODORO).can_create


def test_the_home_folder_cannot_be_a_project() -> None:
    """The sidebar keeps home for Conversations outside a Project."""
    assert not NewProject(home=HOME).with_folder(HOME).can_create


def test_create_is_off_without_a_name() -> None:
    """Root has no folder name to fill in, and spaces are no name."""
    assert not NewProject().with_folder(Path("/")).can_create
    assert not NewProject("  ", POMODORO).can_create
