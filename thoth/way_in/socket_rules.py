from typing import cast

from thoth.saved_rules import SavedRule
from thoth.way_in.socket_area import SocketArea


class SocketRules(SocketArea):
    def rules(self) -> list[SavedRule]:
        return cast(list[SavedRule], self._call("rules.rules"))

    def remove(self, rule: SavedRule) -> None:
        self._call("rules.remove", rule)
