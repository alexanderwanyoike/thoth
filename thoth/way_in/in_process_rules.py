from collections.abc import Callable

from thoth.permissions import SavedRuleJobs, SavedRules
from thoth.saved_rules import SavedRule


class InProcessRules:
    def __init__(self, jobs: SavedRuleJobs, saved: Callable[[], SavedRules]) -> None:
        self._jobs = jobs
        self._saved = saved

    def rules(self) -> list[SavedRule]:
        return self._jobs.rules(self._saved())

    def remove(self, rule: SavedRule) -> None:
        self._jobs.remove(self._saved(), rule)
