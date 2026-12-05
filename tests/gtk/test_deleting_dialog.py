"""What Thoth asks before deleting a Conversation. The dialog draws what the
presenter says."""

from __future__ import annotations

from gi.repository import Adw

from thoth.ui.deleting import deleting_dialog
from thoth.ui.history_presenter import DeletingView

VIEW = DeletingView(
    heading="Delete “Make me a calm theme”?",
    body="This erases the conversation.",
    confirm="Delete",
)


def test_it_draws_what_the_presenter_says() -> None:
    dialog = deleting_dialog(VIEW)
    assert dialog.get_heading() == VIEW.heading
    assert dialog.get_body() == VIEW.body
    assert dialog.get_response_label("delete") == "Delete"


def test_deleting_is_marked_as_destructive_and_cancel_is_the_way_out() -> None:
    dialog = deleting_dialog(VIEW)
    assert dialog.get_close_response() == "cancel"
    assert dialog.get_response_appearance("delete") == (
        Adw.ResponseAppearance.DESTRUCTIVE
    )
