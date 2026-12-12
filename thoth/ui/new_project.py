"""The dialog in which a person creates a Project: a name and a folder."""

from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gtk

from thoth.ui.history_presenter import NewProject

#: Asks the person for a folder and hands it on once one is chosen.
type ChooseFolder = Callable[[Callable[[Path], None]], None]


def new_project_dialog(choose_folder: ChooseFolder) -> Adw.AlertDialog:
    dialog = Adw.AlertDialog(heading="New project")
    name = Adw.EntryRow(title="Name")
    folder = Adw.ActionRow(title="Folder", subtitle="None chosen")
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
    dialog.set_response_enabled("create", NewProject().can_create)

    def chosen(path: Path) -> None:
        name.set_text(NewProject(name.get_text()).with_folder(path).name)

    choose.connect("clicked", lambda _b: choose_folder(chosen))
    return dialog
