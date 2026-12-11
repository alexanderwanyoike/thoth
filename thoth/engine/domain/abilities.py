from dataclasses import dataclass


@dataclass(frozen=True)
class Abilities:
    """What an Engine can do beyond answering, which the window offers only
    when it can."""

    #: Put the files back to before a question, to edit it or try it again.
    go_back: bool = True
    #: Report the files each answer changed.
    show_changes: bool = True
    #: Take back a message that still waits to be read.
    take_back: bool = True
