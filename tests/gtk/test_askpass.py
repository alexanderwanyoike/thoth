"""The helper's own dialog, for a sudo that is not the agent's (ADR 0018)."""

from __future__ import annotations

import pytest
from gi.repository import Gtk

from thoth.permissions import request_of
from thoth.ui import askpass
from thoth.ui.askpass import AdminDialog

from .conftest import find, texts

PACMAN = request_of(("sudo", "-A", "pacman", "-S", "cowsay"))


def dialog() -> tuple[AdminDialog, list[str | None]]:
    answers: list[str | None] = []
    return AdminDialog(PACMAN, asker="claude", on_answer=answers.append), answers


def test_the_dialog_names_the_program_asking_and_the_command() -> None:
    window, _ = dialog()
    assert "claude needs your password to run:" in texts(window)
    assert "pacman -S cowsay" in texts(window)


def test_allow_answers_with_the_password() -> None:
    window, answers = dialog()
    find(window, Gtk.PasswordEntry).set_text("hunter2")
    find(window, Gtk.Button, "Allow").emit("clicked")
    assert answers == ["hunter2"]


def test_deny_answers_with_nothing() -> None:
    window, answers = dialog()
    find(window, Gtk.Button, "Deny").emit("clicked")
    assert answers == [None]


def test_closing_the_dialog_denies() -> None:
    window, answers = dialog()
    window.emit("close-request")
    assert answers == [None]


def test_the_dialog_answers_once() -> None:
    window, answers = dialog()
    find(window, Gtk.PasswordEntry).set_text("hunter2")
    find(window, Gtk.Button, "Allow").emit("clicked")
    window.emit("close-request")
    assert answers == ["hunter2"]


def test_with_no_display_there_is_no_dialog_and_no_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(askpass.Gdk.Display, "get_default", lambda: None)
    assert askpass.ask_person("claude", PACMAN) is None


def test_an_expired_password_card_tells_sudo_why_it_did_not_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from types import SimpleNamespace

    from gi.repository import GLib

    from thoth.permissions import EXPIRED, EXPIRED_REASON

    def expired(*_args, **_kwargs):
        raise GLib.Error("expired")

    monkeypatch.setattr(
        askpass.Gio, "bus_get_sync", lambda *_: SimpleNamespace(call_sync=expired)
    )
    monkeypatch.setattr(askpass.Gio.DBusError, "get_remote_error", lambda _: EXPIRED)

    assert askpass.ask_harness(PACMAN, "").error == EXPIRED
    assert capsys.readouterr().err.strip() == EXPIRED_REASON
