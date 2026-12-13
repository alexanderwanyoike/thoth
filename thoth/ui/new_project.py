"""The dialog in which a person creates a Project: a name and a folder."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from thoth.ui.history_presenter import NewProject

#: Asks the person for a folder and hands it on once one is chosen.
type ChooseFolder = Callable[[Callable[[Path], None]], None]


def folder_chooser(parent: Gtk.Window) -> ChooseFolder:
    """The system's folder chooser, over the window."""

    def choose(chosen: Callable[[Path], None]) -> None:
        def finished(dialog: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
            try:
                picked = dialog.select_folder_finish(result)
            except GLib.Error:
                return
            if picked is not None and (path := picked.get_path()) is not None:
                chosen(Path(path))

        Gtk.FileDialog(title="Choose the project's folder").select_folder(
            parent, None, finished
        )

    return choose


def new_project_dialog(
    choose_folder: ChooseFolder,
    create: Callable[[str, Path], None],
    *,
    home: Path | None = None,
) -> Adw.AlertDialog:
    held = NewProject(home=home)
    dialog = Adw.AlertDialog(heading="New project")
    name = Adw.EntryRow(title="Name")
    folder = Adw.ActionRow(title="Folder", subtitle=held.folder_note)
    choose = Gtk.Button(label="Choose…", valign=Gtk.Align.CENTER)
    folder.add_suffix(choose)
    folder.set_activatable_widget(choose)
    rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    rows.add_css_class("boxed-list")
    rows.append(name)
    rows.append(folder)
    dialog.set_extra_child(rows)
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("create", "Create")
    dialog.set_response_appearance("create", Adw.ResponseAppearance.SUGGESTED)
    dialog.set_close_response("cancel")
    dialog.set_response_enabled("create", held.can_create)

    def chosen(path: Path) -> None:
        nonlocal held
        held = NewProject(name.get_text(), held.folder, held.home).with_folder(path)
        name.set_text(held.name)
        folder.set_subtitle(held.folder_note)
        dialog.set_response_enabled("create", held.can_create)

    def typed(_entry: Adw.EntryRow) -> None:
        nonlocal held
        held = replace(held, name=name.get_text())
        dialog.set_response_enabled("create", held.can_create)

    def answered(_dialog: Adw.AlertDialog, response: str) -> None:
        if response == "create" and held.folder is not None:
            create(name.get_text(), held.folder)

    choose.connect("clicked", lambda _b: choose_folder(chosen))
    name.connect("changed", typed)
    dialog.connect("response", answered)
    return dialog
