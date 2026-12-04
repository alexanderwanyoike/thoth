"""The rules Always allow here saved, read and taken back through a use case
in permissions, with a fake Engine."""

from __future__ import annotations

from pathlib import Path

from thoth.permissions import SavedRuleJobs
from thoth.saved_rules import SavedRule

RULE = SavedRule("rul_1", "edit", "*.css", Path("/home/tester/Code/timer"))


class Engine:
    def __init__(self) -> None:
        self.removed: list[str] = []

    def saved_rules(self) -> list[SavedRule]:
        return [RULE]

    def remove_saved_rule(self, rule: str) -> None:
        self.removed.append(rule)


class Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.lines.append((kind, fields))


def test_the_saved_rules_are_read_from_the_engine() -> None:
    assert SavedRuleJobs(Log()).rules(Engine()) == [RULE]


def test_taking_back_a_rule_removes_it_at_the_engine_and_logs_it() -> None:
    engine, log = Engine(), Log()

    SavedRuleJobs(log).remove(engine, RULE)

    assert engine.removed == ["rul_1"]
    assert log.lines == [
        (
            "rule-removed",
            {
                "action": "edit",
                "resource": "*.css",
                "project": "/home/tester/Code/timer",
            },
        )
    ]


def test_a_rule_with_no_project_is_logged_with_none() -> None:
    log = Log()
    anywhere = SavedRule("rul_2", "edit", "*.css", None)

    SavedRuleJobs(log).remove(Engine(), anywhere)

    assert log.lines[0][1]["project"] is None
