from enum import Enum


class Answer(Enum):
    """The person's answer to a card."""

    ONCE = "once"
    #: Left to the Engine, which keeps allowing it in the Project.
    ALWAYS = "always"
    DENY = "deny"
