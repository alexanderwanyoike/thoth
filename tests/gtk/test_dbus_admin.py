"""Sudo's helper waits on a D-Bus call for the admin password; the adapter
answers that call as the use case says."""

from __future__ import annotations

from gi.repository import GLib

from thoth.permissions.adapters.dbus_admin import DBusAdminCall


class Invocation:
    def __init__(self) -> None:
        self.values: list[tuple[bool, str]] = []
        self.errors: list[tuple[str, str]] = []

    def return_value(self, value: GLib.Variant) -> None:
        self.values.append(value.unpack())

    def return_dbus_error(self, name: str, message: str) -> None:
        self.errors.append((name, message))


def test_allowing_hands_the_password_to_the_helper() -> None:
    invocation = Invocation()

    DBusAdminCall(invocation).allow("hunter2")

    assert invocation.values == [(True, "hunter2")]


def test_denying_hands_the_helper_no_password() -> None:
    invocation = Invocation()

    DBusAdminCall(invocation).deny()

    assert invocation.values == [(False, "")]


def test_refusing_answers_with_the_error_and_no_password() -> None:
    invocation = Invocation()

    DBusAdminCall(invocation).refuse("dev.osiris.Harness.Admin.Refused", "why")

    assert (invocation.values, invocation.errors) == (
        [],
        [("dev.osiris.Harness.Admin.Refused", "why")],
    )
