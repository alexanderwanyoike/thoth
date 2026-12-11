"""A plan Engine answers only a person's question."""

import pytest

from tests.test_engine_router import CLAUDE, ClaudeEngine
from tests.test_harness import FakeEngine
from thoth.engine import EngineError, a_person_asks
from thoth.engine.application.engine_router import EngineRouter


def plan_router() -> tuple[EngineRouter, ClaudeEngine, list[dict[str, str]]]:
    refused: list[dict[str, str]] = []
    routed = EngineRouter(lambda **fields: refused.append(fields))
    routed.use("opencode", FakeEngine())
    claude = ClaudeEngine()
    routed.use("claude", claude, plan=True)
    return routed, claude, refused


def test_a_call_no_person_started_is_refused_and_logged() -> None:
    routed, claude, refused = plan_router()
    with pytest.raises(EngineError, match="only a person's question"):
        routed.start(CLAUDE)
    assert claude.started == []
    assert refused == [
        {
            "call": "start",
            "engine": "claude",
            "caller": "test_plan_engine.py:"
            + "test_a_call_no_person_started_is_refused_and_logged",
        }
    ]


def test_a_persons_question_reaches_a_plan_engine() -> None:
    routed, claude, refused = plan_router()
    with a_person_asks():
        session = routed.start(CLAUDE)
        routed.send(session, "hello")
    assert (claude.started, claude.sent, refused) == (
        [CLAUDE],
        [(session, "hello")],
        [],
    )


def test_a_send_no_person_started_is_refused() -> None:
    routed, claude, refused = plan_router()
    with a_person_asks():
        session = routed.start(CLAUDE)
    with pytest.raises(EngineError):
        routed.send(session, "carry on")
    assert (claude.sent, [r["call"] for r in refused]) == ([], ["send"])


def test_opencode_answers_with_no_person_marked() -> None:
    routed, _, refused = plan_router()
    session = routed.start(None)
    routed.send(session, "hello")
    assert refused == []
