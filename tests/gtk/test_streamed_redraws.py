"""How often the window draws an answer again while it streams."""

from __future__ import annotations

import time
from collections.abc import Callable
from types import SimpleNamespace

from gi.repository import GLib

from thoth.conversations import Conversation
from thoth.engine import Finished, Text
from thoth.ui.engine_reactions import EngineReactions
from thoth.ui.redraw_pace import RedrawPace, RedrawTimes


class Window:
    """Draws that take ``cost`` seconds, and GTK ``layout`` seconds after them,
    on a clock the test moves."""

    def __init__(self, cost: float = 0.0, layout: float = 0.0) -> None:
        self.cost = cost
        self.layout = layout
        self.now = 0.0
        self.draws = 0
        #: When each draw put off is due, and what does it.
        self.due: list[tuple[float, Callable[[], bool]]] = []
        #: What waits for GTK to be done with the last draw.
        self.settling: list[Callable[[], bool]] = []

    def refresh(self) -> None:
        self.draws += 1
        self.now += self.cost

    def later(self, milliseconds: int, work: Callable[[], bool]) -> None:
        self.due.append((self.now + milliseconds / 1000, work))

    def settled(self, work: Callable[[], bool]) -> None:
        self.settling.append(work)

    def settle(self) -> None:
        """GTK lays out and paints what was drawn."""
        self.now += self.layout
        self.settling.pop(0)()

    def wait(self) -> float:
        """Move the clock to the next draw put off; how long that was."""
        at, work = self.due.pop(0)
        waited = at - self.now
        self.now = at
        work()
        return waited


def reactions(window: Window) -> EngineReactions:
    talk = Conversation(session="ses_1")
    host = SimpleNamespace(
        conversation=talk, conversation_of=lambda _session: talk, window=lambda: window
    )
    return EngineReactions(
        host, RedrawTimes(window.later, window.settled, lambda: window.now)
    )


def test_words_that_come_together_are_drawn_once() -> None:
    """Each draw reads the whole answer again, so drawing at every word kept
    the window busy for longer the longer the answer was."""
    window = Window()
    heard = reactions(window)

    for word in ("one ", "two ", "three "):
        heard.draw(Text("ses_1", word))

    assert window.draws == 0
    assert window.wait() <= 0.1
    assert window.draws == 1
    assert window.due == []


def test_a_slow_draw_leaves_the_window_most_of_the_time() -> None:
    window = Window(cost=0.1)
    heard = reactions(window)
    heard.draw(Text("ses_1", "one "))
    window.wait()
    window.settle()

    heard.draw(Text("ses_1", "two "))

    assert window.wait() >= 0.4


def test_a_slow_layout_counts_as_the_draw_it_follows() -> None:
    """Review of #226: a long code block takes GTK far longer to lay out than
    the window to draw, so the window stayed busy all the time."""
    window = Window(layout=0.1)
    heard = reactions(window)
    heard.draw(Text("ses_1", "one "))
    window.wait()
    window.settle()

    heard.draw(Text("ses_1", "two "))

    assert window.wait() >= 0.4


def test_words_that_come_during_the_layout_are_drawn_after_it() -> None:
    window = Window()
    heard = reactions(window)
    heard.draw(Text("ses_1", "one "))
    window.wait()

    heard.draw(Text("ses_1", "two "))
    assert window.due == []
    window.settle()
    window.wait()

    assert window.draws == 2


def test_words_never_wait_more_than_a_second() -> None:
    window = Window(cost=2)
    heard = reactions(window)
    heard.draw(Text("ses_1", "one "))
    window.wait()
    window.settle()

    heard.draw(Text("ses_1", "two "))

    assert window.wait() <= 1.001


def test_the_end_of_an_answer_is_drawn_at_once() -> None:
    window = Window()
    heard = reactions(window)
    heard.draw(Text("ses_1", "one "))

    heard.draw(Finished("ses_1"))

    assert window.draws == 1


def test_words_are_drawn_though_the_window_is_never_idle() -> None:
    """Review of #226: with every frame slow, the wait for GTK to be done with
    a draw never ended, and words stayed hidden until the answer did."""
    draws: list[float] = []
    pace = RedrawPace(lambda: draws.append(time.monotonic()), RedrawTimes())

    def word() -> bool:
        pace.soon()
        return True

    busy = GLib.idle_add(word)
    try:
        assert settle_busy(lambda: len(draws) >= 2, 3)
    finally:
        GLib.source_remove(busy)


def settle_busy(until: Callable[[], bool], seconds: float) -> bool:
    """Run a loop that always has work, which settle would wait on for good."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not until():
        GLib.MainContext.default().iteration(False)
    return until()
