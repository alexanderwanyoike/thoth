"""Asks the harness-drawer@osiris Cinnamon extension, over the session bus,
to place the drawer. It is the adapter for placement's Extension port."""

from collections.abc import Callable

from gi.repository import Gio, GLib

BUS = "dev.osiris.HarnessDrawer"
PATH = "/dev/osiris/HarnessDrawer"
#: Milliseconds to wait for the extension before the window falls back.
TIMEOUT = 1000


def session_bus() -> Gio.DBusConnection | None:
    """The session bus connection the window registers on, or none."""
    try:
        return Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error:
        return None


class CinnamonExtension:
    def __init__(self, connection: Callable[[], Gio.DBusConnection | None]) -> None:
        self._connection = connection

    def close(self, failed: Callable[[], None]) -> None:
        self._call("Close", None, failed)

    def expand(self, expanded: bool, failed: Callable[[], None]) -> None:
        self._call("Expand", GLib.Variant("(b)", (expanded,)), failed)

    def _call(
        self, method: str, parameters: GLib.Variant | None, failed: Callable[[], None]
    ) -> None:
        connection = self._connection()
        if connection is None:
            failed()
            return

        def answered(bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
            try:
                bus.call_finish(result)
            except GLib.Error:
                failed()

        connection.call(
            BUS,
            PATH,
            BUS,
            method,
            parameters,
            None,
            Gio.DBusCallFlags.NONE,
            TIMEOUT,
            None,
            answered,
        )
