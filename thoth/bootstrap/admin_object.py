"""The local admin helper's D-Bus object, independent of any Screen."""

from collections.abc import Callable

from gi.repository import Gio, GLib

from thoth.permissions import REFUSED, AdminCall
from thoth.way_in import LocalAdmin


class AdminObject:
    def __init__(
        self,
        ingress: LocalAdmin,
        call_of: Callable[[Gio.DBusMethodInvocation], AdminCall],
        engines: Callable[[], frozenset[int]],
        known: Callable[[str], bool],
    ) -> None:
        self._ingress = ingress
        self._call_of = call_of
        self._engines = engines
        self._known = known

    def method_call(
        self,
        connection: Gio.DBusConnection,
        sender: str,
        _path: str,
        _interface: str,
        _method: str,
        parameters: GLib.Variant,
        invocation: Gio.DBusMethodInvocation,
    ) -> None:
        """The helper asks; who it is comes from the bus, never from what it
        says about itself."""
        command, _prompt = parameters.unpack()

        call = self._call_of(invocation)

        def identified(bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
            try:
                (pid,) = bus.call_finish(result).unpack()
            except GLib.Error:
                call.refuse(REFUSED, "the caller is unknown")
                return
            self.asked(pid, command, call)

        connection.call(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "GetConnectionUnixProcessID",
            GLib.Variant("(s)", (sender,)),
            GLib.VariantType("(u)"),
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            identified,
        )

    def asked(self, caller: int, command: list[str], call: AdminCall) -> None:
        self._ingress.ask(
            caller,
            command,
            call,
            engines=self._engines(),
            known=self._known,
        )
