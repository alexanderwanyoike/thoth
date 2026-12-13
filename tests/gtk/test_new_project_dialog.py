"""The dialog in which a person creates a Project. It draws what the
history presenter holds; the folder comes from a chooser it is given."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gio, Gtk

from thoth.ui.new_project import ChooseFolder, folder_chooser, new_project_dialog

from .conftest import find, settle, widgets

HOME = Path("/home/tester")
POMODORO = HOME / "Code" / "pomodoro"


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


def folder_row(dialog: Adw.AlertDialog) -> Adw.ActionRow:
    return next(
        w
        for w in widgets(drawn(dialog))
        if isinstance(w, Adw.ActionRow) and w.get_title() == "Folder"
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

    assert folder_row(dialog).get_subtitle() == str(POMODORO)


def test_choosing_home_keeps_create_off_and_says_why() -> None:
    dialog = new_project_dialog(choosing(HOME), kept_nowhere, home=HOME)

    choose_folder(dialog)

    assert not dialog.get_response_enabled("create")
    assert folder_row(dialog).get_subtitle() == (
        "/home/tester holds the Conversations outside a Project. Choose another folder."
    )


def test_create_follows_the_name_as_it_is_typed() -> None:
    dialog = new_project_dialog(choosing(Path("/")), kept_nowhere)
    choose_folder(dialog)
    assert not dialog.get_response_enabled("create")

    name_entry(dialog).set_text("Everything")
    assert dialog.get_response_enabled("create")

    name_entry(dialog).set_text("")
    assert not dialog.get_response_enabled("create")


def test_create_hands_on_the_name_and_folder_shown() -> None:
    created: list[tuple[str, Path]] = []
    dialog = new_project_dialog(
        choosing(POMODORO), lambda name, folder: created.append((name, folder))
    )
    choose_folder(dialog)
    name_entry(dialog).set_text("Timer")

    dialog.emit("response", "create")

    assert created == [("Timer", POMODORO)]


def test_create_hands_on_the_name_without_its_outer_spaces() -> None:
    created: list[tuple[str, Path]] = []
    dialog = new_project_dialog(
        choosing(POMODORO), lambda name, folder: created.append((name, folder))
    )
    choose_folder(dialog)
    name_entry(dialog).set_text("  Timer ")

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


def system_chooser() -> Gtk.FileChooserDialog | None:
    """With no portal, as under Xvfb, GTK draws its own chooser window."""
    return next(
        (
            w
            for w in Gtk.Window.list_toplevels()
            if isinstance(w, Gtk.FileChooserDialog)
        ),
        None,
    )


def in_folder(chooser: Gtk.FileChooserDialog) -> Path | None:
    """The chooser moves to a folder only once it has read it."""
    folder = chooser.get_current_folder()
    path = folder.get_path() if folder is not None else None
    return Path(path) if path is not None else None


def test_the_system_folder_chooser_hands_on_the_folder_picked(tmp_path: Path) -> None:
    window = Gtk.Window()
    picked: list[Path] = []

    folder_chooser(window)(picked.append)
    assert settle(lambda: system_chooser() is not None)
    chooser = system_chooser()
    assert chooser is not None
    chooser.set_current_folder(Gio.File.new_for_path(str(tmp_path)))
    assert settle(lambda: in_folder(chooser) == tmp_path)
    chooser.response(Gtk.ResponseType.ACCEPT)

    assert settle(lambda: picked == [tmp_path])
