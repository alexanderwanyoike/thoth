"""The Project button in a new Conversation's composer: where the
Conversation will run, chosen before the first message."""

from __future__ import annotations

from pathlib import Path

from gi.repository import Gtk

from tests.gtk.conftest import find, texts, widgets
from thoth.conversations import Conversation, SavedProject, SavedProjects
from thoth.ui.history_presenter import SidebarView

from .test_drawer import drawer

TIMER = SavedProject("Timer", Path("/home/tester/Code/timer"), "2026-12-12T10:00Z")


def test_a_new_conversation_shows_the_project_button_reading_no_project() -> None:
    window, _ = drawer()

    window.refresh()

    button = window.composer.project_menu
    assert button.get_visible()
    assert "No project" in texts(button)
    # The level button, hidden with no model, is the model button's own.
    assert window.composer.model_menu.get_next_sibling() is window.composer.effort_menu
    assert window.composer.effort_menu.get_next_sibling() is button


def test_the_menu_lists_the_saved_projects_and_new_project() -> None:
    window, _ = drawer()
    window.app.history.projects = SavedProjects((TIMER,))

    window.refresh()

    menu = window.composer.project_menu.get_popover()
    assert texts(menu) == ["No project", "Timer", "New project…"]


def face(window) -> str:
    (label,) = [
        w
        for w in widgets(window.composer.project_menu.get_child())
        if isinstance(w, Gtk.Label)
    ]
    return label.get_text()


def choose(window, name: str) -> None:
    menu = window.composer.project_menu.get_popover()
    find(menu, Gtk.Button, name).emit("clicked")


def test_choosing_a_project_starts_the_conversation_there_keeping_the_text() -> None:
    window, _ = drawer()
    app = window.app
    app.history.projects = SavedProjects((TIMER,))

    def new_conversation(folder=None) -> bool:
        """As the application's: a fresh Conversation, drawn afresh."""
        app.conversation = Conversation(folder=folder)
        window.clear()
        window.refresh()
        return True

    app.new_conversation = new_conversation
    window.refresh()
    window.entry.get_buffer().set_text("Build a pomodoro timer")

    choose(window, "Timer")

    assert app.conversation.folder == TIMER.folder
    assert face(window) == "Timer"
    buffer = window.entry.get_buffer()
    assert buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False) == (
        "Build a pomodoro timer"
    )


def test_new_project_asks_for_one_and_starts_the_conversation_in_it() -> None:
    window, _ = drawer()
    app = window.app
    asked, started = [], []
    app.history.ask_to_create_project = lambda then=None: asked.append(then)
    app.new_conversation = lambda folder=None: started.append(folder)
    window.refresh()

    choose(window, "New project…")
    (created,) = asked
    created(TIMER.folder)

    assert started == [TIMER.folder]


def test_the_project_button_is_gone_after_the_first_message() -> None:
    window, _ = drawer()
    window.refresh()

    window.app.conversation.asked("Build a pomodoro timer")
    window.refresh()

    assert not window.composer.project_menu.get_visible()


def test_the_button_takes_a_new_projects_name_once_the_history_is_read() -> None:
    """A Project made from the composer is started in before the history
    that names it is read again."""
    window, _ = drawer()
    window.app.conversation = Conversation(folder=TIMER.folder)
    window.refresh()

    window.app.history.projects = SavedProjects((TIMER,))
    window.show_history(SidebarView((), ()))

    assert face(window) == "Timer"


def test_a_refresh_with_nothing_changed_leaves_the_menu_as_it_is() -> None:
    """The window refreshes on every Engine event; rows drawn again would
    take the focus from a menu the person has open."""
    window, _ = drawer()
    window.refresh()
    rows = window.composer.project_menu.get_popover().get_child()

    window.refresh()

    assert window.composer.project_menu.get_popover().get_child() is rows


def test_the_project_button_has_an_arrow_and_a_folder_as_the_model_button_has() -> None:
    """Beside the model button, which shows an arrow and its maker's mark."""
    window, _ = drawer()
    window.refresh()

    icons = [
        w.get_icon_name()
        for w in widgets(window.composer.project_menu.get_child())
        if isinstance(w, Gtk.Image)
    ]
    assert icons == ["pan-down-symbolic", "folder-symbolic"]


def test_new_project_is_set_apart_from_the_projects() -> None:
    """It makes a Project rather than choosing one."""
    window, _ = drawer()
    window.app.history.projects = SavedProjects((TIMER,))
    window.refresh()

    rows = window.composer.project_menu.get_popover().get_child()
    last = rows.get_last_child()

    assert last.get_label() == "New project…"
    assert isinstance(last.get_prev_sibling(), Gtk.Separator)


def test_the_menus_rows_start_at_the_left_as_a_list_of_names_does() -> None:
    window, _ = drawer()
    window.app.history.projects = SavedProjects((TIMER,))
    window.refresh()

    rows = window.composer.project_menu.get_popover()
    labels = [w for w in widgets(rows) if isinstance(w, Gtk.Label)]

    assert labels and all(label.get_xalign() == 0 for label in labels)
