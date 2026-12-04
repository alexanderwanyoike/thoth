"""An answer's state moves only as its machine allows: a table of the moves
allowed and refused."""

from __future__ import annotations

import pytest

from thoth.conversations import MoveNotAllowed, State, Turn

ENDINGS = (State.DONE, State.STOPPED, State.FAILED)
ALLOWED = [
    (State.WAITING, State.ANSWERING),
    (State.WAITING, State.DONE),
    (State.WAITING, State.STOPPED),
    (State.WAITING, State.FAILED),
    (State.ANSWERING, State.DONE),
    (State.ANSWERING, State.STOPPED),
    (State.ANSWERING, State.FAILED),
    # The Engine can go on with an answer it ended: a cut-in resumes it at
    # once, and a session still running after Thoth restarts goes on.
    (State.DONE, State.ANSWERING),
    (State.STOPPED, State.ANSWERING),
    (State.FAILED, State.ANSWERING),
    # And it can end an answer again with nothing written between: the last
    # ending wins.
    *((start, to) for start in ENDINGS for to in ENDINGS),
]
REFUSED = [(start, to) for start in State for to in State if (start, to) not in ALLOWED]


@pytest.mark.parametrize(("start", "to"), ALLOWED)
def test_an_allowed_move_is_made(start: State, to: State) -> None:
    turn = Turn("make it calm", state=start)

    turn.move(to)

    assert turn.state is to


@pytest.mark.parametrize(("start", "to"), REFUSED)
def test_a_move_that_is_not_allowed_raises(start: State, to: State) -> None:
    turn = Turn("make it calm", state=start)

    with pytest.raises(MoveNotAllowed):
        turn.move(to)

    assert turn.state is start


def test_the_state_is_not_set_past_the_machine() -> None:
    turn = Turn("make it calm")

    with pytest.raises(AttributeError):
        turn.state = State.DONE
