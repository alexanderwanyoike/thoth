from enum import Enum


class State(Enum):
    WAITING = "waiting"
    ANSWERING = "answering"
    DONE = "done"
    STOPPED = "stopped"
    FAILED = "failed"


#: Where an answer can go from each state: on while it waits or is written,
#: and back to being written when the Engine goes on with one it ended (a
#: cut-in resumes it, a session still running after a restart goes on).
MOVES: dict[State, frozenset[State]] = {
    State.WAITING: frozenset(
        {State.ANSWERING, State.DONE, State.STOPPED, State.FAILED}
    ),
    State.ANSWERING: frozenset({State.DONE, State.STOPPED, State.FAILED}),
    State.DONE: frozenset({State.ANSWERING}),
    State.STOPPED: frozenset({State.ANSWERING}),
    State.FAILED: frozenset({State.ANSWERING}),
}


#: An answer that has ended; one ending counts, a second says nothing new.
ENDED = frozenset({State.DONE, State.STOPPED, State.FAILED})
