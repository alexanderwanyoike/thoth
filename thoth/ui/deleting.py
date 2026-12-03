"""The question Thoth asks before deleting a Conversation."""

from gi.repository import Adw

from thoth.ui.history_presenter import DeletingView


def deleting_dialog(view: DeletingView) -> Adw.AlertDialog:
    dialog = Adw.AlertDialog(heading=view.heading, body=view.body)
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("delete", view.confirm)
    dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
    dialog.set_close_response("cancel")
    return dialog
