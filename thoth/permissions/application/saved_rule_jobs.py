from thoth.permissions.ports import Logs, SavedRules
from thoth.saved_rules import SavedRule


class SavedRuleJobs:
    """The rules Always allow here saved. The Engine that keeps them is the
    one connected now, which changes with each connection, so it is given
    with each call."""

    def __init__(self, log: Logs) -> None:
        self._log = log

    def rules(self, saved: SavedRules) -> list[SavedRule]:
        return saved.saved_rules()

    def remove(self, saved: SavedRules, rule: SavedRule) -> None:
        """Take back what Always allow here saved: the Engine asks again."""
        saved.remove_saved_rule(rule.id)
        self._log.write(
            "rule-removed",
            action=rule.action,
            resource=rule.resource,
            project=str(rule.project) if rule.project else None,
        )
