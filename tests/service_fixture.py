"""Child process for the headless service integration tests."""

import os
import signal
import sys
from pathlib import Path
from queue import Queue
from threading import Timer

from osiris.platform import FakeIdentity, RealFileSystem
from osiris.provision.upgrade import Upgrade

from tests.fake_notices import SilentNotices
from tests.test_harness import FakeEngine
from thoth.bootstrap.connection import Connected
from thoth.bootstrap.not_connected import NotConnected
from thoth.bootstrap.runtime import build_runtime
from thoth.bootstrap.service import ServiceOptions, run_service
from thoth.engine import Finished, Past, PastTurn, Stopped, Text
from thoth.permissions import AGENT_SUDO, HELPER


class FixtureEngine(FakeEngine):
    def __init__(self, home):
        super().__init__()
        self.home = home
        self.pending = Queue()

    def conversations(self):
        return [Past("ses_prior", "Earlier question", self.home, 1.0)]

    def where(self, _session):
        return self.home

    def history(self, session):
        return (
            [PastTurn("Earlier question", "Earlier answer", None, "msg_prior")]
            if session == "ses_prior"
            else []
        )

    def active_sessions(self):
        return frozenset({"ses_prior"})

    def waiting(self, _session):
        return []

    def stop(self, session):
        self.pending.put(Stopped(session))

    def events(self, on_ready=None):
        if on_ready is not None:
            on_ready()
        while True:
            yield self.pending.get()

    def send(self, session, text, references=()):
        message = super().send(session, text, references)
        self.pending.put(Text(session, "The fake Engine answered."))
        self.pending.put(Finished(session))
        return message


def main():
    root = Path(sys.argv[1])
    home = root / "home"
    home.mkdir(exist_ok=True)
    marker = root / "upgrade"
    marker.write_text("old")
    files = RealFileSystem()
    engine = FixtureEngine(home)

    def connect():
        assert os.environ["SUDO_ASKPASS"] == HELPER
        assert os.environ["PATH"].split(":")[0] == str(Path(AGENT_SUDO).parent)
        return Connected(engine, NotConnected().accounts, 1)

    runtime = build_runtime(
        files,
        FakeIdentity(uid=os.getuid(), home=home),
        SilentNotices(),
        connect=connect,
        recover=True,
    )
    fallback = Timer(12, lambda: os.kill(os.getpid(), signal.SIGTERM))
    fallback.daemon = True
    fallback.start()
    try:
        exit_code = run_service(
            runtime.client,
            root / "box.sock",
            os.getuid(),
            (Upgrade(files, marker),),
            options=ServiceOptions(
                poll=1,
                background_busy=runtime.work.busy,
                presence=lambda screen, session, visible: runtime.notices.show(
                    screen, session, visible=visible
                ),
            ),
        )
    finally:
        fallback.cancel()
    assert exit_code == os.EX_TEMPFAIL
    assert not any(
        name.startswith(
            ("gi.repository.Gtk", "gi.repository.Gdk", "gi.repository.Adw", "thoth.ui")
        )
        for name in sys.modules
    )
    print("Headless service exited without importing GTK.")


if __name__ == "__main__":
    main()
