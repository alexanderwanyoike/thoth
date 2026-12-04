from enum import Enum


class State(Enum):
    WAITING = "waiting"
    ANSWERING = "answering"
    DONE = "done"
    STOPPED = "stopped"
    FAILED = "failed"


_ENDINGS = frozenset({State.DONE, State.STOPPED, State.FAILED})

#: Where an answer can go from each state: on while it waits or is written;
#: once ended, back to being written when the Engine goes on with it (a
#: cut-in resumes it, a session still running after a restart goes on), or
#: to another ending, which wins, when the Engine ends it again with nothing
#: written between.
MOVES: dict[State, frozenset[State]] = {
    State.WAITING: frozenset({State.ANSWERING}) | _ENDINGS,
    State.ANSWERING: _ENDINGS,
    State.DONE: frozenset({State.ANSWERING}) | _ENDINGS,
    State.STOPPED: frozenset({State.ANSWERING}) | _ENDINGS,
    State.FAILED: frozenset({State.ANSWERING}) | _ENDINGS,
}
