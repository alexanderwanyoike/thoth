"""What Thoth asks before going back to before a question (#158). The
dialog draws what the presenter says."""

from __future__ import annotations

from gi.repository import Adw

from thoth.ui.changes_presenter import GoingBackView
from thoth.ui.going_back import going_back_dialog

VIEW = GoingBackView(
    heading="Edit this question?",
    lost="This question and its answer leave the Conversation.",
    confirm="Go back and edit",
)


def test_it_draws_what_the_presenter_says() -> None:
    dialog = going_back_dialog(VIEW)
    assert dialog.get_heading() == "Edit this question?"
    assert dialog.get_body() == VIEW.lost
    assert dialog.get_response_label("back") == "Go back and edit"


def test_going_back_is_marked_as_losing_something_and_cancel_is_the_way_out() -> None:
    dialog = going_back_dialog(VIEW)
    assert dialog.get_close_response() == "cancel"
    assert dialog.get_response_appearance("back") == Adw.ResponseAppearance.DESTRUCTIVE
