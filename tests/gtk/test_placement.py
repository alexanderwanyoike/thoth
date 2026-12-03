"""Placement summons, closes and expands Thoth's drawer. The Cinnamon
extension places it; without the extension the window does what it can."""

from __future__ import annotations

from collections.abc import Callable

from thoth.ui.placement import Placement


class Window:
    def __init__(self) -> None:
        self.did: list[str] = []

    def summon(self) -> None:
        self.did.append("summon")

    def hidden(self) -> None:
        self.did.append("hidden")

    def minimize(self) -> None:
        self.did.append("minimize")

    def maximize(self) -> None:
        self.did.append("maximize")

    def unmaximize(self) -> None:
        self.did.append("unmaximize")


class Extension:
    """The extension's D-Bus calls; ``there`` says whether it answers."""

    def __init__(self, there: bool = True) -> None:
        self.there = there
        self.asked: list[tuple[str, ...]] = []

    def close(self, failed: Callable[[], None]) -> None:
        self.asked.append(("close",))
        if not self.there:
            failed()

    def expand(self, expanded: bool, failed: Callable[[], None]) -> None:
        self.asked.append(("expand", str(expanded)))
        if not self.there:
            failed()


def placement(there: bool = True) -> tuple[Placement, Window, Extension]:
    window, extension = Window(), Extension(there)
    return Placement(lambda: window, extension), window, extension


def test_expanding_asks_the_extension_to_fill_the_screen() -> None:
    subject, window, extension = placement()

    subject.expand(True)

    assert extension.asked == [("expand", "True")]
    assert window.did == []


def test_without_the_extension_expanding_maximises_the_window() -> None:
    subject, window, _ = placement(there=False)

    subject.expand(True)
    subject.expand(False)

    assert window.did == ["maximize", "unmaximize"]


def test_summoning_shows_the_drawer_and_it_is_open() -> None:
    subject, window, _ = placement()

    subject.summon()

    assert subject.open is True
    assert window.did == ["summon"]


def test_closing_puts_away_what_floats_and_asks_the_extension() -> None:
    subject, window, extension = placement()
    subject.summon()

    subject.close()

    assert subject.open is False
    assert window.did == ["summon", "hidden"]
    assert extension.asked == [("close",)]


def test_without_the_extension_closing_minimises_the_window() -> None:
    subject, window, _ = placement(there=False)

    subject.close()

    assert window.did == ["hidden", "minimize"]


def test_before_the_window_is_built_there_is_nothing_to_place() -> None:
    """GTK builds the drawer only when the application activates."""
    subject = Placement(lambda: None, Extension(there=False))

    subject.summon()
    subject.expand(True)
    subject.close()

    assert subject.open is False
