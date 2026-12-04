"""Sudo's helper asks the Harness for an admin password over D-Bus."""

from gi.repository import Gio, GLib


class DBusAdminCall:
    """The helper's waiting call, answered once."""

    def __init__(self, invocation: Gio.DBusMethodInvocation) -> None:
        self._invocation = invocation

    def allow(self, password: str) -> None:
        self._invocation.return_value(GLib.Variant("(bs)", (True, password)))

    def deny(self) -> None:
        self._invocation.return_value(GLib.Variant("(bs)", (False, "")))

    def refuse(self, error: str, reason: str) -> None:
        self._invocation.return_dbus_error(error, reason)
