"""The dialog in which a person creates a Project. It draws what the
history presenter holds; the folder comes from a chooser it is given."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gtk

from thoth.ui.new_project import ChooseFolder, new_project_dialog

from .conftest import find, widgets

POMODORO = Path("/home/tester/Code/pomodoro")


def never_chosen(_chosen: Callable[[Path], None]) -> None:
    pass


def kept_nowhere(_name: str, _folder: Path) -> None:
    pass


def choosing(folder: Path) -> ChooseFolder:
    return lambda chosen: chosen(folder)


def drawn(dialog: Adw.AlertDialog) -> Gtk.Widget:
    """An alert dialog holds its extra child apart until it is presented."""
    return dialog.get_extra_child()


def name_entry(dialog: Adw.AlertDialog) -> Adw.EntryRow:
    return next(
        w
        for w in widgets(drawn(dialog))
        if isinstance(w, Adw.EntryRow) and w.get_title() == "Name"
    )


def choose_folder(dialog: Adw.AlertDialog) -> None:
    find(drawn(dialog), Gtk.Button, "Choose…").emit("clicked")


def test_create_is_off_before_a_folder_is_chosen() -> None:
    dialog = new_project_dialog(never_chosen, kept_nowhere)

    assert not dialog.get_response_enabled("create")


def test_choosing_a_folder_fills_a_blank_name() -> None:
    dialog = new_project_dialog(choosing(POMODORO), kept_nowhere)

    choose_folder(dialog)

    assert name_entry(dialog).get_text() == "pomodoro"


def test_choosing_a_folder_keeps_a_typed_name() -> None:
    dialog = new_project_dialog(choosing(POMODORO), kept_nowhere)
    name_entry(dialog).set_text("Timer")

    choose_folder(dialog)

    assert name_entry(dialog).get_text() == "Timer"


def test_choosing_another_folder_replaces_the_name_filled_from_the_first() -> None:
    folders = iter([POMODORO, POMODORO.with_name("timer")])
    dialog = new_project_dialog(lambda chosen: chosen(next(folders)), kept_nowhere)

    choose_folder(dialog)
    choose_folder(dialog)

    assert name_entry(dialog).get_text() == "timer"


def test_choosing_a_folder_turns_create_on() -> None:
    dialog = new_project_dialog(choosing(POMODORO), kept_nowhere)

    choose_folder(dialog)

    assert dialog.get_response_enabled("create")


def test_the_folder_row_shows_the_chosen_folder() -> None:
    dialog = new_project_dialog(choosing(POMODORO), kept_nowhere)

    choose_folder(dialog)

    folder = next(
        w
        for w in widgets(drawn(dialog))
        if isinstance(w, Adw.ActionRow) and w.get_title() == "Folder"
    )
    assert folder.get_subtitle() == str(POMODORO)


def test_create_hands_on_the_name_and_folder_shown() -> None:
    created: list[tuple[str, Path]] = []
    dialog = new_project_dialog(
        choosing(POMODORO), lambda name, folder: created.append((name, folder))
    )
    choose_folder(dialog)
    name_entry(dialog).set_text("Timer")

    dialog.emit("response", "create")

    assert created == [("Timer", POMODORO)]


def test_cancel_creates_nothing() -> None:
    created: list[tuple[str, Path]] = []
    dialog = new_project_dialog(
        choosing(POMODORO), lambda name, folder: created.append((name, folder))
    )
    choose_folder(dialog)

    dialog.emit("response", "cancel")

    assert created == []
