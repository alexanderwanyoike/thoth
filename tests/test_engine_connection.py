"""The Engine connection finds the Engine, says when it cannot, and tries
again, so the window never builds or finds an Engine itself."""

from collections.abc import Iterator

from thoth.bootstrap.connection import Connected, EngineConnection


class FakeEngine:
    def __init__(self, *events: object) -> None:
        self._events = events

    def events(self) -> Iterator[object]:
        yield from self._events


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

    seen: list[tuple[str, object]] = []
    connection = EngineConnection(connect, wait=lambda: None)
    for _ in range(2):
        connection.run_once(
            on_connected=lambda connected: seen.append(("connected", connected.pid)),
            on_event=lambda event: seen.append(("event", event)),
            on_problem=lambda message: seen.append(("problem", message)),
        )

    assert seen == [
        ("problem", "The Engine is not reachable: refused"),
        ("connected", 42),
        ("event", "first event"),
    ]
