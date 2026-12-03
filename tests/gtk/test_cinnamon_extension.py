"""The adapter that asks the Cinnamon extension, over D-Bus, to place the
drawer, and says when it does not answer."""

from __future__ import annotations

from gi.repository import GLib

from thoth.ui.cinnamon_extension import BUS, PATH, CinnamonExtension


class Connection:
    """A session bus that answers each call at once, or fails it."""

    def __init__(self, answers: bool = True) -> None:
        self.answers = answers
        self.calls: list[tuple[object, ...]] = []

    def call(self, bus, path, interface, method, parameters, *rest) -> None:
        self.calls.append((bus, path, interface, method, parameters))
        rest[-1](self, None)

    def call_finish(self, _result: object) -> None:
        if not self.answers:
            raise GLib.Error("No such interface")


def test_expanding_calls_the_extensions_expand() -> None:
    connection, failed = Connection(), []

    CinnamonExtension(lambda: connection).expand(True, lambda: failed.append(1))

    bus, path, interface, method, parameters = connection.calls[0]
    assert (bus, path, interface, method) == (BUS, PATH, BUS, "Expand")
    assert parameters.unpack() == (True,)
    assert failed == []


def test_closing_calls_the_extensions_close() -> None:
    connection = Connection()

    CinnamonExtension(lambda: connection).close(lambda: None)

    assert connection.calls[0][3] == "Close"


def test_an_extension_that_does_not_answer_has_failed() -> None:
    failed: list[str] = []

    CinnamonExtension(lambda: Connection(answers=False)).close(
        lambda: failed.append("close")
    )

    assert failed == ["close"]


def test_with_no_session_bus_the_call_has_failed_at_once() -> None:
    failed: list[str] = []

    CinnamonExtension(lambda: None).expand(False, lambda: failed.append("expand"))

    assert failed == ["expand"]


def test_the_session_bus_is_the_one_the_window_registers_on() -> None:
    """GApplication registers on the shared session bus connection, so the
    adapter can be built before the window; with no session bus, none."""
    from gi.repository import Gio

    from thoth.ui.cinnamon_extension import session_bus

    try:
        expected = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error:
        expected = None

    assert session_bus() is expected
