from enum import Enum, auto


class AdminOutcome(Enum):
    MISSING = auto()
    ANSWERED = auto()
    EXPIRED = auto()
