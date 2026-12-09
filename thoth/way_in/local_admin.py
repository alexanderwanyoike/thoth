from collections.abc import Callable, Sequence
from typing import Protocol

from thoth.permissions import AdminCall


class LocalAdmin(Protocol):
    def ask(
        self,
        caller: int,
        command: Sequence[str],
        call: AdminCall,
        *,
        engine: int | None,
        known: Callable[[str], bool],
    ) -> None: ...
