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


class MarkedHarness:
    """Notes whether each call came with a person's mark."""

    def __init__(self) -> None:
        self.marked: list[tuple[str, bool]] = []

    def ask(self, session, text, references=(), *, opening=None, opened=None):
        from thoth.engine import asked_by_a_person

        self.marked.append(("ask", asked_by_a_person()))
        return session or "ses_1", "msg_1"

    def send_now(self, session, text, references=()):
        from thoth.engine import asked_by_a_person

        self.marked.append(("send_now", asked_by_a_person()))
        return "msg_2"


def test_ask_queue_and_send_now_are_a_persons_calls() -> None:
    from tests.test_asking_use_cases import Reports
    from thoth.conversations import Ask, Conversation, Queue

    harness, conversation = MarkedHarness(), Conversation()
    conversation.session = "ses_1"
    turn = conversation.asked("hello")
    Ask(harness, Reports(), lambda: None).ask(conversation, turn, ())
    Queue(harness, Reports()).queue(conversation, "and this", ())
    Queue(harness, Reports()).send_now(conversation, "now", ())
    assert harness.marked == [("ask", True), ("ask", True), ("send_now", True)]


def test_an_answer_to_a_card_reaches_a_plan_engine() -> None:
    from thoth.engine import Reply

    routed, _, refused = plan_router()
    with a_person_asks():
        session = routed.start(CLAUDE)
    routed.reply(session, "per_1", Reply.ONCE, "")
    routed.answer_form(session, "form_1", {"q": "yes"})
    assert refused == []


def test_a_refusal_the_log_cannot_keep_is_still_refused() -> None:
    def full_disk(**_fields: str) -> None:
        raise OSError(28, "No space left on device")

    routed = EngineRouter(full_disk)
    claude = ClaudeEngine()
    routed.use("claude", claude, plan=True)
    with pytest.raises(EngineError, match="only a person's question"):
        routed.start(CLAUDE)
    assert claude.started == []
