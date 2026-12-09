from typing import Protocol

from thoth.saved_rules import SavedRule


class RulesClient(Protocol):
    def rules(self) -> list[SavedRule]: ...
    def remove(self, rule: SavedRule) -> None: ...
