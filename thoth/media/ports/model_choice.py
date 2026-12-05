from typing import Protocol


class ModelChoice(Protocol):
    """The Image model the person made their default; None until they do."""

    def read(self) -> str | None: ...

    def save(self, model: str) -> None: ...

    def clear(self) -> None: ...
