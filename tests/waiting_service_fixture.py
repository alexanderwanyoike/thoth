"""Headless service with a fake Engine whose waiting request survives the process."""

import os
import signal
import sys
from pathlib import Path
from threading import Timer

from gi.repository import GLib
from osiris.platform import FakeIdentity, FakeRunner, RealFileSystem

from tests.fake_notices import SilentNotices
from tests.service_fixture import FixtureEngine
from thoth.bootstrap.connection import Connected
from thoth.bootstrap.not_connected import NotConnected
from thoth.bootstrap.runtime import build_runtime
from thoth.bootstrap.service import ServiceOptions, run_service
from thoth.engine import (
    Action,
    EngineError,
    Finished,
    FormAsked,
    FormField,
    PastTurn,
    Text,
    ToolRequested,
)
from thoth.engine.adapters.opencode.service import SERVICE_FILE, locate


class WaitingEngine(FixtureEngine):
    def __init__(self, root, card, raise_first):
        super().__init__(root / "home")
        self.root = root
        self.raise_first = raise_first
        self.card = (
            ToolRequested("ses_prior", "request", Action.COMMAND, ("ls",))
            if card == "approval"
            else FormAsked(
                "ses_prior",
                "request",
                (FormField("name", "Name", "Which?", custom=True),),
            )
        )

    def conversations(self):
        return super().conversations() if self.raise_first else []

    def waiting(self, session):
        return (
            [self.card]
            if session == "ses_prior" and (self.root / "pending").exists()
            else []
        )

    def events(self, on_ready=None):
        if on_ready is not None:
            on_ready()
        if self.raise_first:
            (self.root / "pending").touch()
            yield self.card
            (self.root / "raised").touch()
        yield from super().events()

    def history(self, session):
        if (self.root / "answered").exists():
            return [
                PastTurn(
                    "Earlier question", "Continued after the card.", None, "msg_prior"
                )
            ]
        return super().history(session)

    def reply(self, session, request, answer, message):
        fail = self.root / "fail-reply"
        if fail.exists():
            fail.unlink()
            raise EngineError("HTTP 500: busy")
        super().reply(session, request, answer, message)
        self._continue(session, request)

    def answer_form(self, session, form, answers):
        super().answer_form(session, form, answers)
        self._continue(session, form)

    def _continue(self, session, request):
        assert request == "request" and session == "ses_prior"
        (self.root / "pending").unlink()
        (self.root / "answered").touch()
        self.pending.put(Text(session, "Continued after the card."))
        self.pending.put(Finished(session))


def main():
    root = Path(sys.argv[1])
    home = root / "home"
    home.mkdir(exist_ok=True)
    engine = WaitingEngine(root, sys.argv[2], sys.argv[3] == "raise")
    files = RealFileSystem()
    identity = FakeIdentity(uid=os.getuid(), home=home)

    def connect():
        if files.exists(home / SERVICE_FILE):
            engine.credential = locate(files, identity, FakeRunner())
            assert engine.credential.password == "synthetic-test-only"
            (root / "credential-reader").write_text(str(os.getpid()))
        return Connected(engine, NotConnected().accounts, 1)

    runtime = build_runtime(
        files,
        identity,
        SilentNotices(),
        connect=connect,
        recover=True,
    )

    def stop():
        if not (root / "stop").exists():
            return True
        os.kill(os.getpid(), signal.SIGTERM)
        return False

    GLib.timeout_add(25, stop)
    fallback = Timer(25, lambda: os.kill(os.getpid(), signal.SIGTERM))
    fallback.daemon = True
    fallback.start()
    try:
        assert (
            run_service(
                runtime.client,
                root / "box.sock",
                os.getuid(),
                (),
                options=ServiceOptions(
                    background_busy=runtime.work.busy,
                    presence=lambda screen, session, visible: runtime.notices.show(
                        screen, session, visible=visible
                    ),
                ),
            )
            == 0
        )
    finally:
        fallback.cancel()
    assert not any(
        name.startswith(
            ("gi.repository.Gtk", "gi.repository.Gdk", "gi.repository.Adw", "thoth.ui")
        )
        for name in sys.modules
    )
    print("Waiting service exited.")


if __name__ == "__main__":
    main()
