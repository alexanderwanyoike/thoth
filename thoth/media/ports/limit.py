from typing import Protocol


class Limit(Protocol):
    """The daily limit's count of pictures."""

    def take(self) -> None:
        """Count one picture, or refuse it."""
        ...

    def give_back(self) -> None:
        """Take back the count of the last picture, which was not spent."""
        ...
