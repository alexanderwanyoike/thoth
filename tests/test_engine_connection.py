"""The Engine connection finds the Engine, says when it cannot, and tries
again, so the window never builds or finds an Engine itself."""

import json
import threading
from collections.abc import Callable, Iterator

import pytest
from osiris.platform import FakeFileSystem

from tests.test_harness import HOME, NOON, FakeEngine as Recording, asking_the_person
from thoth.bootstrap.connection import Connected, EngineConnection
from thoth.conversations import LoggedEngine
from thoth.engine import Engine, Question, Stopped
from thoth.harness import Harness
from thoth.log import LOG_FILE, HarnessLog


class FakeEngine:
    def __init__(self, *events: object) -> None:
        self._events = events

    def events(self, on_ready: Callable[[], None] | None = None) -> Iterator[object]:
        if on_ready is not None:
            on_ready()
        yield from self._events


class Listener:
    def __init__(self) -> None:
        self.seen: list[tuple[str, object]] = []

    def engine_connected(self, connected: Connected) -> None:
        self.seen.append(("connected", connected.pid))

    def engine_event(self, event: object) -> None:
        self.seen.append(("event", event))

    def engine_unreachable(self, message: str) -> None:
        self.seen.append(("problem", message))


class Idle:
    """A Harness that asks nothing."""

    def reconnect(self, engine: object, *, restarted: bool) -> None:
        pass


class FakeLog:
    def write(self, kind: str, **fields: object) -> None:
        pass

    def forget(self, session: str) -> None:
        pass


def test_a_failed_connect_is_reported_and_the_next_one_connects() -> None:
    engine = FakeEngine(Stopped("ses_9"))
    attempts: list[Exception | Connected] = [
        ConnectionRefusedError("refused"),
        Connected(engine=engine, accounts=object(), pid=42),
    ]

    def connect() -> Connected:
        attempt = attempts.pop(0)
        if isinstance(attempt, Exception):
            raise attempt
        return attempt

    listener = Listener()
    connection = EngineConnection(
        connect, wait=lambda: None, harness=Idle(), log=FakeLog()
    )
    for _ in range(2):
        connection.run_once(listener)

    assert listener.seen == [
        ("problem", "The Engine is not reachable: refused"),
        ("connected", 42),
        ("event", Stopped("ses_9")),
        ("problem", "The Engine is not reachable: event stream ended"),
    ]


def test_it_connects_again_each_time_the_engine_goes_away() -> None:
    """A restarted service ends the event stream; the next connect finds it."""

    class Stopped(Exception):
        pass

    connects: list[int] = []

    def connect() -> Connected:
        connects.append(len(connects))
        return Connected(engine=FakeEngine(), accounts=object(), pid=len(connects))

    waits = iter([None, None, Stopped()])

    def wait() -> None:
        if isinstance(stop := next(waits), Exception):
            raise stop

    connection = EngineConnection(connect, wait=wait, harness=Idle(), log=FakeLog())
    with pytest.raises(Stopped):
        connection.run(Listener())

    assert connects == [0, 1, 2]


class FakeHarness:
    """Asks a question in its session on the first connect it is given."""

    def __init__(self) -> None:
        self.given: list[tuple[Engine, bool]] = []

    def reconnect(self, engine: Engine, *, restarted: bool) -> None:
        if not self.given:
            engine.send("ses_1", Question("hello"))
        self.given.append((engine, restarted))


def test_each_connect_gives_the_harness_the_engine_logged() -> None:
    """The composition root builds the Harness before the Engine connects,
    so the first connect is a reconnect too, and the Conversation goes on
    after the Engine's service restarts."""
    files, harness = FakeFileSystem(), FakeHarness()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    first, second = Recording(), Recording()
    connects = iter(
        [
            Connected(engine=first, accounts=object(), pid=1),
            Connected(engine=second, accounts=object(), pid=2, restarted=False),
        ]
    )
    connection = EngineConnection(
        lambda: next(connects), wait=lambda: None, harness=harness, log=log
    )

    connection.run_once(Listener())
    connection.run_once(Listener())

    assert [type(engine) for engine, _ in harness.given] == [LoggedEngine] * 2
    assert [restarted for _, restarted in harness.given] == [True, False]
    assert first.sent == [("ses_1", "hello")]
    assert json.loads(files.read(HOME / LOG_FILE))["kind"] == "sent"


def test_the_events_of_a_session_sent_on_before_a_reconnect_are_logged() -> None:
    """A service that ran on keeps answering across the reconnect."""
    files, harness = FakeFileSystem(), FakeHarness()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    after = Recording(stream=[Stopped("ses_1")])
    connects = iter(
        [
            Connected(engine=Recording(), accounts=object(), pid=1),
            Connected(engine=after, accounts=object(), pid=1, restarted=False),
        ]
    )
    connection = EngineConnection(
        lambda: next(connects), wait=lambda: None, harness=harness, log=log
    )

    connection.run_once(Listener())
    connection.run_once(listener := Listener())

    assert listener.seen[1:] == [
        ("event", Stopped("ses_1")),
        ("problem", "The Engine is not reachable: event stream ended"),
    ]
    kinds = [
        json.loads(line)["kind"] for line in files.read(HOME / LOG_FILE).splitlines()
    ]
    assert kinds == ["sent", "stopped"]


def test_a_question_asked_before_the_engine_connects_is_sent_once_it_does() -> None:
    """Thoth ADR 0005: the Harness is built first and holds the question."""
    files = FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    harness = Harness(
        Recording(), directory=HOME, policy=asking_the_person(log), connected=False
    )
    engine = Recording()
    connection = EngineConnection(
        lambda: Connected(engine=engine, accounts=object(), pid=1),
        wait=lambda: None,
        harness=harness,
        log=log,
    )
    asking = threading.Thread(target=harness.ask, args=(None, Question("hello")))
    asking.start()

    connection.run_once(Listener())
    asking.join(timeout=5)

    assert engine.sent == [("ses_1", "hello")]


def test_waiting_cards_read_the_connected_engine_without_a_window() -> None:
    from thoth.bootstrap.engine_access import EngineAccess
    from thoth.bootstrap.not_connected import NotConnected
    from thoth.conversations import RestoreWaiting
    from thoth.engine import FormAsked

    access = EngineAccess(NotConnected())
    engine = FakeEngine()
    waiting = FormAsked("ses_1", "question", ())
    engine.waiting = lambda session: [waiting] if session == "ses_1" else []
    seen = []
    restore = RestoreWaiting(lambda: access.current.engine, seen.append)

    class Reader(Listener):
        def engine_connected(self, _connected: Connected) -> None:
            restore("ses_1")

    connection = EngineConnection(
        lambda: Connected(engine, object(), 42),
        wait=lambda: None,
        harness=Idle(),
        log=FakeLog(),
        on_connected=access.use,
    )
    connection.run_once(Reader())
    assert seen == [waiting]


def test_recovery_begins_after_the_event_stream_is_open() -> None:
    order = []

    class Recorded(FakeEngine):
        def events(self, on_ready=None):
            order.append("subscribed")
            if on_ready:
                on_ready()
            yield Stopped("ses_1")

    connection = EngineConnection(
        lambda: Connected(Recorded(), object(), 42),
        wait=lambda: None,
        harness=Idle(),
        log=FakeLog(),
        on_connected=lambda _: order.append("recovered"),
    )
    connection.run_once(Listener())
    assert order == ["subscribed", "recovered"]


def test_engine_event_work_does_not_block_the_main_loop() -> None:
    from thoth.bootstrap.service_events import EngineServiceEvents

    event = Stopped("ses_1")
    seen = []
    queued = []
    listener = EngineServiceEvents(None, seen.append, queued.append)
    listener.engine_event(event)
    assert seen == [event]
    assert queued == []
