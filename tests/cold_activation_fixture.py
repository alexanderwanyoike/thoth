"""Start the absent window from the service through a real isolated session bus."""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from gi.repository import Gio, GLib
from osiris.platform import SubprocessRunner

from thoth.bootstrap.desktop_bus import DesktopBus
from thoth.desktop import WINDOW_BUS
from thoth.permissions import BUS_NAME


def wait_for(check):
    context = GLib.MainContext.default()
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        if check():
            return True
        time.sleep(0.005)
    return False


def main():
    root = Path(sys.argv[1])
    folder = root / "osiris" / "harness"
    folder.mkdir(parents=True, exist_ok=True)
    runner = SubprocessRunner(sink=lambda _: None)
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture,
            sys.executable,
            "-m",
            "tests.screen_socket_fixture",
            str(folder),
        )
        desktop = DesktopBus(
            Gio.Application(application_id=BUS_NAME),
            SimpleNamespace(method_call=lambda *_: None),
        )
        try:
            assert wait_for(lambda: (folder / "box.sock").exists())
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            reply = bus.call_sync(
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "NameHasOwner",
                GLib.Variant("(s)", (WINDOW_BUS,)),
                GLib.VariantType.new("(b)"),
                Gio.DBusCallFlags.NONE,
                3000,
                None,
            )
            assert reply.unpack() == (False,)
            desktop.open("ses_1")
            marker = root / "screen-opened"
            assert wait_for(lambda: marker.exists() and marker.read_text() == "ses_1")
            print("The cold D-Bus action opened the GTK Screen on ses_1.")
        finally:
            (folder / "stop").touch()
            desktop.close()
        assert service.result(timeout=8) == "The fake service exited."


if __name__ == "__main__":
    main()
