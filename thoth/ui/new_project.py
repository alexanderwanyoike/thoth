"""The dialog in which a person creates a Project: a name and a folder."""

from gi.repository import Adw

from thoth.ui.history_presenter import NewProject


def new_project_dialog() -> Adw.AlertDialog:
    dialog = Adw.AlertDialog(heading="New project")
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("create", "Create")
    dialog.set_response_appearance("create", Adw.ResponseAppearance.SUGGESTED)
    dialog.set_close_response("cancel")
    dialog.set_response_enabled("create", NewProject().can_create)
    return dialog
