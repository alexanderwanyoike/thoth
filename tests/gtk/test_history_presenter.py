"""What the sidebar shows of the history, decided without GTK."""

from __future__ import annotations

from pathlib import Path

from thoth.conversations import SavedProjects
from thoth.engine import Past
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


def test_projects_come_first_with_their_conversations_then_the_rest() -> None:
    view = sidebar_view(
        [TIMER, THEME], HOME, SavedProjects(), current=None, statuses={}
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
    view = sidebar_view([BLANK], HOME, SavedProjects(), current=None, statuses={})

    assert view.loose == (ConversationRow("ses_blank", "Untitled"),)


def test_each_conversation_says_how_it_stands_and_which_is_on_screen() -> None:
    view = sidebar_view(
        [THEME, BLANK],
        HOME,
        SavedProjects(),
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
