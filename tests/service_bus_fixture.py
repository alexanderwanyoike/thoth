"""Exercise the public service action and the private Screen action on D-Bus."""

import sys
import time
from types import SimpleNamespace

from gi.repository import Gio, GLib

from thoth.bootstrap.desktop_bus import SCREEN_BUS, DesktopBus
from thoth.permissions import BUS_NAME


def main():
    seen = []
    screen = Gio.Application(application_id=SCREEN_BUS)
    action = Gio.SimpleAction.new("open-conversation", GLib.VariantType.new("s"))
    action.connect("activate", lambda _, value: seen.append(value.get_string()))
    screen.add_action(action)
    assert screen.register(None)
    desktop = DesktopBus(
        Gio.Application(application_id=BUS_NAME),
        SimpleNamespace(method_call=lambda *_: None),
    )
    try:
        public = Gio.DBusActionGroup.get(
            Gio.bus_get_sync(Gio.BusType.SESSION),
            BUS_NAME,
            "/" + BUS_NAME.replace(".", "/"),
        )
        public.activate_action("open-conversation", GLib.Variant("s", "ses_demo"))
        context = GLib.MainContext.default()
        deadline = time.monotonic() + 3
        while not seen and time.monotonic() < deadline:
            while context.pending():
                context.iteration(False)
            time.sleep(0.005)
        assert seen == ["ses_demo"]
        assert not any(
            name.startswith(("gi.repository.Gtk", "gi.repository.Gdk", "thoth.ui"))
            for name in sys.modules
        )
        print("The public action reached the Screen without GTK.")
    finally:
        desktop.close()


if __name__ == "__main__":
    main()
