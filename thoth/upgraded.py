from typing import Protocol


class Upgraded(Protocol):
    def restart_due(self, *, in_use: bool) -> bool: ...
