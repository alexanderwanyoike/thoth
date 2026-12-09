from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from thoth.bootstrap.engine_link import Connection


class EngineAccess:
    """The current Engine's ports, independent of the Screen."""

    def __init__(self, initial: Connection) -> None:
        self.current = initial

    def use(self, connection: Connection) -> None:
        self.current = connection
