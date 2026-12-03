"""The window reacts to its Engine connection: it shows when the Engine is
not reachable, takes the Engine and its accounts when it connects, and hands
each event to the Harness. The composition root builds that connection."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from osiris.apps.user_css import UserCss
from osiris.platform import FakeFileSystem, FakeIdentity, FakeRunner
from osiris.platform.processes import FakeProcesses

from thoth.bootstrap.connection import Connected, EngineConnection
from thoth.bootstrap.main import build
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.settings import Models
from thoth.ui import app as main
from thoth.ui.given import Given
from thoth.unread import Unread

from .conftest import settle

HOME = Path("/home/tester")


def given(
    make_harness: Callable[[object, object], object] | None = None,
) -> Given:
    """What the composition root gives the window, with fakes."""
    files = FakeFileSystem()
    log = HarnessLog(files, HOME / "log.jsonl")
    return Given(
        files=files,
        home=HOME,
        runner=FakeRunner(),
        processes=FakeProcesses({}),
        uid=1000,
        models=Models(default=None, fallback=None),
        unread=Unread(files, HOME),
        upgrades=(),
        log=log,
        user_css=UserCss(HOME / "gtk.css"),
        make_harness=make_harness
        or (lambda engine, model: Harness(engine, log, model, directory=HOME)),
    )


class FakeConnection:
    """Runs the steps it is given once, on the caller's thread."""

    def __init__(self, *steps: tuple[str, object]) -> None:
        self._steps = steps

    def run(self, listener) -> None:
        handlers = {
            "connected": listener.engine_connected,
            "event": listener.engine_event,
            "problem": listener.engine_unreachable,
        }
        for kind, value in self._steps:
            handlers[kind](value)


def recording(app: main.Application, *names: str) -> list[str]:
    called: list[str] = []
    for name in names:
        setattr(app, name, lambda *_args, name=name: called.append(name) or False)
    return called


def test_an_unreachable_engine_is_the_problem_the_window_shows() -> None:
    app = main.Application(
        FakeConnection(("problem", "The Engine is not reachable: refused")), given()
    )
    called = recording(app, "_refresh")

    app._listen()

    assert app.problem == "The Engine is not reachable: refused"
    assert settle(lambda: called == ["_refresh"])


def test_a_connection_gives_the_window_its_engine_and_accounts() -> None:
    accounts = object()
    app = main.Application(
        FakeConnection(
            ("connected", Connected(engine=object(), accounts=accounts, pid=7))
        ),
        given(),
    )
    called = recording(
        app, "_refresh", "refresh_offers", "start_waiting", "load_history"
    )

    app._listen()

    assert app.engine_pid == 7
    assert app.accounts is accounts
    assert app.harness is not None
    assert settle(lambda: len(called) == 4)
    assert sorted(called) == [
        "_refresh",
        "load_history",
        "refresh_offers",
        "start_waiting",
    ]


def test_each_event_goes_through_the_harness_to_the_conversation() -> None:
    class FakeHarness:
        def handle(self, event: str) -> str:
            return f"handled {event}"

    app = main.Application(FakeConnection(("event", "Finished")), given())
    app.harness = FakeHarness()
    applied: list[str] = []
    app._apply = lambda event: applied.append(event) or False

    app._listen()

    assert settle(lambda: applied == ["handled Finished"])


def test_an_event_before_the_engine_connects_is_dropped() -> None:
    app = main.Application(FakeConnection(("event", "Finished")), given())
    applied: list[str] = []
    app._apply = applied.append

    app._listen()

    assert not settle(lambda: bool(applied), seconds=0.2)


def test_the_composition_root_gives_the_window_an_engine_connection() -> None:
    app = build(FakeFileSystem(), FakeIdentity(home=Path("/home/tester")))

    assert isinstance(app.connection, EngineConnection)


def test_the_window_acts_for_the_user_the_identity_names() -> None:
    """Admin requests are checked against this uid, so it comes through the
    Identity port like the home folder."""
    app = build(FakeFileSystem(), FakeIdentity(uid=4321, home=HOME))

    assert app.uid == 4321


def test_a_reconnect_gives_the_same_harness_the_new_engine() -> None:
    """The Conversation goes on after the Engine's service restarts."""
    made: list[object] = []
    reconnected: list[object] = []

    class FakeHarness:
        def reconnect(self, engine: object, *, restarted: bool) -> None:
            reconnected.append(engine)

    def make(engine: object, _model: object) -> FakeHarness:
        made.append(engine)
        return FakeHarness()

    first, second = object(), object()
    app = main.Application(
        FakeConnection(
            ("connected", Connected(engine=first, accounts=object(), pid=1)),
            ("connected", Connected(engine=second, accounts=object(), pid=2)),
        ),
        given(make_harness=make),
    )
    recording(app, "_refresh", "refresh_offers", "start_waiting", "load_history")

    app._listen()

    assert made == [first]
    assert reconnected == [second]


def test_the_harness_the_composition_root_makes_starts_in_the_home_folder() -> None:
    app = build(FakeFileSystem(), FakeIdentity(home=HOME))

    harness = app.make_harness(object(), None)

    assert isinstance(harness, Harness)
    assert harness.directory == HOME


@pytest.mark.parametrize("restarted", [False, True])
def test_a_reconnect_tells_the_harness_what_the_connection_says(
    restarted: bool,
) -> None:
    """Whether the service is a new one is the connection's to say; the
    process id may be unknown, so the window does not guess from it."""
    seen: list[bool] = []

    class FakeHarness:
        def reconnect(self, _engine: object, *, restarted: bool) -> None:
            seen.append(restarted)

    app = main.Application(
        FakeConnection(
            ("connected", Connected(engine=object(), accounts=object(), pid=1)),
            (
                "connected",
                Connected(
                    engine=object(), accounts=object(), pid=2, restarted=restarted
                ),
            ),
        ),
        given(make_harness=lambda _engine, _model: FakeHarness()),
    )
    recording(app, "_refresh", "refresh_offers", "start_waiting", "load_history")

    app._listen()

    assert seen == [restarted]
