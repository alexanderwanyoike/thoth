"""What the sidebar shows of the history, decided without GTK."""

from __future__ import annotations

from pathlib import Path

from thoth.engine import Past
from thoth.status import Status
from thoth.ui.history_presenter import (
    ConversationRow,
    DeletingView,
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


def test_folding_keeps_the_headings_but_hides_both_groups_contents() -> None:
    view = sidebar_view(
        [TIMER, THEME], HOME, current=None, statuses={}, folded={POMODORO, HOME}
    )
    assert view.projects[0].folded and not view.projects[0].conversations
    assert view.loose_folded and not view.loose


def test_projects_come_first_with_their_conversations_then_the_rest() -> None:
    view = sidebar_view([TIMER, THEME], HOME, current=None, statuses={})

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
    view = sidebar_view([BLANK], HOME, current=None, statuses={})

    assert view.loose == (ConversationRow("ses_blank", "Untitled"),)


def test_each_conversation_says_how_it_stands_and_which_is_on_screen() -> None:
    view = sidebar_view(
        [THEME, BLANK],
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
