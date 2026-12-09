from collections.abc import Callable

from gi.repository import Gio, GLib

from thoth.bootstrap.admin_object import AdminObject
from thoth.desktop import WINDOW_BUS, WINDOW_PATH
from thoth.permissions import INTERFACE_XML, OBJECT_PATH


class DesktopBus:
    def __init__(
        self,
        application: Gio.Application,
        admin: AdminObject,
        *,
        window_of: Callable[
            [Gio.DBusConnection, str, str], Gio.ActionGroup
        ] = Gio.DBusActionGroup.get,
    ) -> None:
        self._application = application
        # A notice's click comes back to the application that sent it.
        opening = Gio.SimpleAction.new("open-conversation", GLib.VariantType.new("s"))
        opening.connect(
            "activate",
            lambda _, target: self._window.activate_action("open-conversation", target),
        )
        application.add_action(opening)
        if not application.register(None) or application.get_is_remote():
            raise RuntimeError("The Thoth desktop bus name is already in use")
        connection = application.get_dbus_connection()
        if connection is None:
            raise RuntimeError("The desktop session bus is not reachable")
        self._connection = connection
        self._window = window_of(connection, WINDOW_BUS, WINDOW_PATH)
        interface = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML).interfaces[0]
        self._admin = connection.register_object(
            OBJECT_PATH, interface, admin.method_call, None, None
        )

    def open(self, session: str) -> None:
        self._application.activate_action(
            "open-conversation", GLib.Variant("s", session)
        )

    def close(self) -> None:
        self._connection.unregister_object(self._admin)
