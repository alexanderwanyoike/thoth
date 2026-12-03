from typing import Protocol


class FalKey(Protocol):
    """The person's FAL key, kept where only they can read it."""

    def read(self) -> str | None: ...

    def save(self, key: str) -> None: ...

    def remove(self) -> None: ...


class LimitSetting(Protocol):
    """The daily picture limit the person chose; None is no limit."""

    def read(self) -> int | None: ...

    def set(self, images: int | None) -> None: ...
