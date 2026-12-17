"""Tests that routine tool and answer events omit full snapshots over the Way in."""

from __future__ import annotations

from types import SimpleNamespace

from thoth.conversations import Conversation
from thoth.engine import Action, Answered, ModelRef, Tokens, ToolCalled, ToolFinished
from thoth.way_in.service_reports import ServiceReports


def test_routine_tool_and_answered_events_omit_full_snapshots() -> None:
    talk = Conversation(session="ses_1")
    talk.asked("run tests")
    emitted: list[tuple[str, dict[str, object]]] = []
    client = SimpleNamespace(conversation=lambda _s: talk)
    reports = ServiceReports(
        client,
        lambda method, params, _scope: emitted.append((method, params)),
        lambda _s: frozenset({"screen_1"}),
    )

    for event in (
        ToolCalled("ses_1", "c1", {"command": "pytest"}, False, Action.COMMAND),
        ToolFinished("ses_1", "c1", "ok\n", "", 0),
        Answered("ses_1", ModelRef("p", "m"), Tokens(10, 5, 0, 0, 0), 0.0),
    ):
        talk.apply(event)
        reports.changed(event)

    changed = [params for method, params in emitted if method == "Changed"]
    assert len(changed) == 3
    assert all(params["snapshot"] is None for params in changed)


def test_a_new_turn_that_serves_as_many_osiris_tools_sends_its_snapshot() -> None:
    talk = Conversation(session="ses_1")
    emitted: list[tuple[str, dict[str, object]]] = []
    client = SimpleNamespace(conversation=lambda _s: talk)
    reports = ServiceReports(
        client,
        lambda method, params, _scope: emitted.append((method, params)),
        lambda _s: frozenset({"screen_1"}),
    )

    for question, call in (("apply nord", "c1"), ("apply everforest", "c2")):
        talk.asked(question)
        talk.ran(["osiris_apply_theme"])
        finished = ToolFinished("ses_1", call, "ok\n", "", 0)
        talk.apply(finished)
        reports.changed(finished)

    changed = [params for method, params in emitted if method == "Changed"]
    assert len(changed) == 2
    assert changed[1]["snapshot"] is not None


def test_a_question_tried_again_sends_the_snapshot_of_its_first_osiris_tool() -> None:
    talk = Conversation(session="ses_1")
    emitted: list[tuple[str, dict[str, object]]] = []
    client = SimpleNamespace(conversation=lambda _s: talk)
    reports = ServiceReports(
        client,
        lambda method, params, _scope: emitted.append((method, params)),
        lambda _s: frozenset({"screen_1"}),
    )

    for call in ("c1", "c2"):
        # Trying again drops the latest turn and asks it once more, so the
        # new attempt has the place and the served count of the one before.
        if talk.turns:
            talk.turns.pop()
        talk.asked("apply nord")
        talk.ran(["osiris_apply_theme"])
        finished = ToolFinished("ses_1", call, "ok\n", "", 0)
        talk.apply(finished)
        reports.changed(finished)

    changed = [params for method, params in emitted if method == "Changed"]
    assert len(changed) == 2
    assert changed[1]["snapshot"] is not None
