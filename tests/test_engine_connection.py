"""The Engine connection finds the Engine, says when it cannot, and tries
again, so the window never builds or finds an Engine itself."""

from collections.abc import Iterator

import pytest

from thoth.bootstrap.connection import Connected, EngineConnection


class FakeEngine:
    def __init__(self, *events: object) -> None:
        self._events = events

    def events(self) -> Iterator[object]:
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


def test_a_failed_connect_is_reported_and_the_next_one_connects() -> None:
    engine = FakeEngine("first event")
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
    connection = EngineConnection(connect, wait=lambda: None)
    for _ in range(2):
        connection.run_once(listener)

    assert listener.seen == [
        ("problem", "The Engine is not reachable: refused"),
        ("connected", 42),
        ("event", "first event"),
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

    connection = EngineConnection(connect, wait=wait)
    with pytest.raises(Stopped):
        connection.run(Listener())

    assert connects == [0, 1, 2]
