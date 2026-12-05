"""The question Thoth asks before going back to before a question (#158)."""

from gi.repository import Adw

from thoth.ui.changes_presenter import GoingBackView


def going_back_dialog(view: GoingBackView) -> Adw.AlertDialog:
    dialog = Adw.AlertDialog(heading=view.heading, body=view.lost)
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("back", view.confirm)
    dialog.set_response_appearance("back", Adw.ResponseAppearance.DESTRUCTIVE)
    dialog.set_close_response("cancel")
    return dialog
