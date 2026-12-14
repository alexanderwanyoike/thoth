"""How often the window draws an answer again while it streams."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

from thoth.conversations import Conversation
from thoth.engine import Finished, Text
from thoth.ui.engine_reactions import EngineReactions


class Window:
    """Draws that take ``cost`` seconds on a clock the test moves."""

    def __init__(self, cost: float = 0.0) -> None:
        self.cost = cost
        self.now = 0.0
        self.draws = 0
        #: When each draw put off is due, and what does it.
        self.due: list[tuple[float, Callable[[], bool]]] = []

    def refresh(self) -> None:
        self.draws += 1
        self.now += self.cost

    def later(self, milliseconds: int, work: Callable[[], bool]) -> None:
        self.due.append((self.now + milliseconds / 1000, work))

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
    return EngineReactions(host, later=window.later, clock=lambda: window.now)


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

    heard.draw(Text("ses_1", "two "))

    assert window.wait() >= 0.4


def test_the_end_of_an_answer_is_drawn_at_once() -> None:
    window = Window()
    heard = reactions(window)
    heard.draw(Text("ses_1", "one "))

    heard.draw(Finished("ses_1"))

    assert window.draws == 1
