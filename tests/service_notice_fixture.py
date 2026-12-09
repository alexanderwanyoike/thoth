"""Fake freedesktop notification server in an isolated session bus."""

import os
import time
from types import SimpleNamespace

from gi.repository import Gio, GLib

from thoth.bootstrap.desktop_bus import DesktopBus
from thoth.conversations import Notice
from thoth.conversations.adapters.desktop_notices import DesktopNotices
from thoth.desktop import WINDOW_BUS
from thoth.permissions import BUS_NAME

BUS = "org.freedesktop.Notifications"
PATH = "/org/freedesktop/Notifications"
XML = f"""<node><interface name="{BUS}">
<method name="Notify">
<arg type="s" direction="in"/><arg type="u" direction="in"/>
<arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="as" direction="in"/>
<arg type="a{{sv}}" direction="in"/><arg type="i" direction="in"/>
<arg type="u" direction="out"/>
</method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
</interface></node>"""


def wait_for(condition):
    context = GLib.MainContext.default()
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        if condition():
            return True
        time.sleep(0.005)
    return False


def notification_bus():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    owned = []
    owner = Gio.bus_own_name_on_connection(
        bus,
        BUS,
        Gio.BusNameOwnerFlags.NONE,
        lambda *_: owned.append(True),
        lambda *_: None,
    )
    assert wait_for(lambda: owned)
    calls = []

    def called(_bus, _sender, _path, _interface, name, params, invocation):
        args = params.unpack()
        calls.append((name, args))
        if name == "Notify":
            invocation.return_value(GLib.Variant("(u)", (args[1] or len(calls),)))
        else:
            invocation.return_value(None)

    interface = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
    registered = bus.register_object(PATH, interface, called, None, None)
    return bus, owner, registered, calls


def fake_screen():
    opened = []
    screen = Gio.Application(application_id=WINDOW_BUS)
    action = Gio.SimpleAction.new("open-conversation", GLib.VariantType.new("s"))
    action.connect("activate", lambda _, target: opened.append(target.get_string()))
    screen.add_action(action)
    assert screen.register(None)
    return screen, opened


def main():
    os.environ["GNOTIFICATION_BACKEND"] = "freedesktop"
    bus, owner, registered, calls = notification_bus()
    screen, opened = fake_screen()
    application = Gio.Application(application_id=BUS_NAME)
    desktop = DesktopBus(application, SimpleNamespace(method_call=lambda *_: None))
    notices = DesktopNotices(
        application.send_notification, application.withdraw_notification
    )
    try:
        notices.send("ses_reply", Notice("Osiris replied", "Question\nAnswer"))
        assert wait_for(lambda: len(calls) == 1)
        method, args = calls[0]
        assert method == "Notify"
        assert args[1:6] == (
            0,
            "",
            "Osiris replied",
            "Question\nAnswer",
            ["default", ""],
        )
        assert args[6]["desktop-entry"] == BUS_NAME
        assert args[6]["urgency"] == 1
        assert args[7] == -1
        bus.emit_signal(
            None, PATH, BUS, "ActionInvoked", GLib.Variant("(us)", (1, "default"))
        )
        assert wait_for(lambda: opened == ["ses_reply"])
        notices.send("ses_pending", Notice("Osiris is waiting for you", "Question"))
        assert wait_for(lambda: len(calls) == 2)
        # The broker processes the Notify reply before this round trip returns.
        bus.call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "GetId",
            None,
            GLib.VariantType.new("(s)"),
            Gio.DBusCallFlags.NONE,
            3000,
            None,
        )
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        notices.withdraw("ses_pending")
        assert wait_for(lambda: len(calls) == 3)
        assert calls[-1] == ("CloseNotification", (2,))
        assert screen.get_application_id() == WINDOW_BUS
        print("Notification, click and withdrawal crossed the session bus.")
    finally:
        desktop.close()
        bus.unregister_object(registered)
        Gio.bus_unown_name(owner)


if __name__ == "__main__":
    main()
