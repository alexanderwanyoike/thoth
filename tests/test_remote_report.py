"""What the remote socket may see of an admin password card."""

from thoth.permissions import AdminRequest
from thoth.way_in.admin import encode_admin
from thoth.way_in.remote_report import remote_notification, remote_result

REQUEST = AdminRequest(("pacman", "-S", "cowsay"), "root", False, 400.0, "req_1")


def test_a_result_of_any_method_hides_the_admin_card() -> None:
    value = {"type": "anything", "items": [{"card": encode_admin(REQUEST)}]}
    result = remote_result("a.method.added.later", value, 100.0)
    assert result == {
        "type": "anything",
        "items": [
            {
                "card": {
                    "type": "approve_on_box",
                    "message": "Approve on the box",
                    "minutes_left": 5,
                }
            }
        ],
    }


def test_a_notification_of_any_kind_hides_the_admin_card() -> None:
    message = {
        "jsonrpc": "2.0",
        "method": "AddedLater",
        "params": {"request": encode_admin(REQUEST)},
    }
    sent = remote_notification(message, 100.0)
    assert "command" not in str(sent)
    assert sent["params"] == {
        "request": {
            "type": "approve_on_box",
            "message": "Approve on the box",
            "minutes_left": 5,
        }
    }


def test_an_admin_card_with_a_field_added_is_still_hidden() -> None:
    """Matching the exact fields failed open: one more field let the card,
    command and user through to a linked device."""
    card = {**encode_admin(REQUEST), "session": "ses_1"}
    assert "command" not in str(remote_result("history.conversation", card, 100.0))
