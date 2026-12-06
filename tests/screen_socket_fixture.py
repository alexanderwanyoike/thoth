"""Headless fake service for exercising the actual GTK Screen over its socket."""

import os
import signal
import sys
import time
from pathlib import Path
from threading import Timer

from gi.repository import GLib

from tests.gtk.test_socket_areas import fake_service
from thoth.bootstrap.service import ServiceOptions, run_service
from thoth.permissions import AdminRequest


def main():
    root = Path(sys.argv[1])
    service, _calls = fake_service()
    service.engine.start = lambda: None
    service.workspace.canvas = lambda *_: []
    service.workspace.programs = lambda: []
    talk = service.conversation("ses_1")
    talk.needs_password(
        AdminRequest(
            ("pacman", "-S", "cowsay"),
            expires_at=time.monotonic() + 290,
            request_id="fixture-admin",
        )
    )

    def stop_when_asked():
        if not (root / "stop").exists():
            return True
        os.kill(os.getpid(), signal.SIGTERM)
        return False

    GLib.timeout_add(50, stop_when_asked)
    fallback = Timer(12, lambda: os.kill(os.getpid(), signal.SIGTERM))
    fallback.daemon = True
    fallback.start()
    try:
        assert (
            run_service(
                service,
                root / "box.sock",
                os.getuid(),
                (),
                options=ServiceOptions(presence=lambda *_: False),
            )
            == 0
        )
    finally:
        fallback.cancel()
    print("The fake service exited.")


if __name__ == "__main__":
    main()
