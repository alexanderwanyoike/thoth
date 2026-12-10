"""What the admin password card says, decided without GTK (ADR 0018)."""

from __future__ import annotations

from thoth.permissions import AdminRequest, request_of
from thoth.ui.admin_presenter import AdminView, admin_view, password_given

PACMAN = AdminRequest(("pacman", "-S", "cowsay"))


def test_the_card_says_who_asks_and_shows_the_exact_command() -> None:
    assert admin_view(PACMAN) == AdminView(
        "Osiris needs your password to run:", "pacman -S cowsay", None
    )


def test_another_program_and_another_target_user_are_named() -> None:
    view = admin_view(request_of(("sudo", "-A", "-u", "http", "id")), asker="yay")

    assert view.heading == "yay needs your password to run as http:"


def test_a_script_says_its_contents_are_not_shown() -> None:
    view = admin_view(request_of(("sudo", "-A", "./install.sh")))

    assert view.note == "Runs a script; its contents are not shown."


def test_an_empty_password_is_no_answer() -> None:
    assert (password_given(""), password_given("hunter2")) == (None, "hunter2")


def test_the_expiry_counts_down_and_has_no_time_left_at_the_deadline() -> None:
    from thoth.ui.admin_presenter import expiry_text

    now = [50.0]

    def clock() -> float:
        return now[0]

    assert expiry_text(280.0, clock) == "Expires in 4 min"
    now[0] = 280.0
    assert expiry_text(280.0, clock) is None
