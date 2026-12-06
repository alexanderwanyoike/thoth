from dataclasses import dataclass


@dataclass(frozen=True)
class AnswerRecorded:
    """The records of the ended answer are ready for Screens to read."""

    session: str
