from collections.abc import Callable

from gi.repository import Gio, GLib

from thoth.bootstrap.admin_object import AdminObject
from thoth.permissions import BUS_NAME, INTERFACE_XML, OBJECT_PATH

SCREEN_BUS = f"{BUS_NAME}.Screen"
SCREEN_PATH = "/" + SCREEN_BUS.replace(".", "/")
ACTIONS = (
    ("show", None),
    ("open-conversation", "s"),
    ("new-conversation-in", "s"),
    ("new-conversation-in-with", "(ss)"),
)


class DesktopBus:
    def __init__(
        self,
        application: Gio.Application,
        admin: AdminObject,
        *,
        screen_of: Callable[
            [Gio.DBusConnection, str, str], Gio.ActionGroup
        ] = Gio.DBusActionGroup.get,
    ) -> None:
        self._application = application
        for name, signature in ACTIONS:
            self._add_action(name, signature)
        application.connect("activate", lambda _: self._screen.activate_action("show"))
        if not application.register(None) or application.get_is_remote():
            raise RuntimeError("The Thoth desktop bus name is already in use")
        connection = application.get_dbus_connection()
        if connection is None:
            raise RuntimeError("The desktop session bus is not reachable")
        self._connection = connection
        self._screen = screen_of(connection, SCREEN_BUS, SCREEN_PATH)
        interface = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML).interfaces[0]
        self._admin = connection.register_object(
            OBJECT_PATH, interface, admin.method_call, None, None
        )

    def _add_action(self, name: str, signature: str | None) -> None:
        variant = GLib.VariantType.new(signature) if signature is not None else None
        action = Gio.SimpleAction.new(name, variant)
        action.connect(
            "activate", lambda _, target: self._screen.activate_action(name, target)
        )
        self._application.add_action(action)

    def open(self, session: str) -> None:
        self._application.activate_action(
            "open-conversation", GLib.Variant("s", session)
        )

    def close(self) -> None:
        self._connection.unregister_object(self._admin)
