"""Asking is five use cases in the conversations module, each a command with
one method. Each reports what happened, for the window to show."""

from thoth.conversations import (
    Ask,
    Conversation,
    NotSent,
    Opened,
    Queue,
    Queued,
    Sent,
    Stop,
    TakeBack,
)
from thoth.engine import EngineError, ModelRef, Opening


class Harness:
    def __init__(self, fails: EngineError | None = None) -> None:
        self.fails = fails
        self.asked: list[str] = []
        self.openings: list[object] = []
        self.cut_in: list[str] = []
        self.withdrawn: list[str] = []
        self.stopped = 0

    def ask(
        self,
        session: str | None,
        text: str,
        references: tuple[object, ...] = (),
        *,
        opening=None,
        opened=None,
    ) -> tuple[str, str]:
        if self.fails is not None:
            raise self.fails
        self.openings.append(opening)
        if session is None:
            session = "ses_1"
            if opened is not None:
                opened(session)
        self.asked.append(text)
        return session, f"msg_{len(self.asked)}"

    def send_now(
        self, session: str, text: str, references: tuple[object, ...] = ()
    ) -> str:
        self.cut_in.append(text)
        return "msg_now"

    def withdraw(self, session: str, message: str) -> None:
        self.withdrawn.append(message)

    def stop(self, session: str | None) -> None:
        self.stopped += 1


class Reports:
    def __init__(self) -> None:
        self.reported: list[object] = []

    def report(self, change: object) -> None:
        self.reported.append(change)


def test_a_question_asked_is_sent_and_its_message_reported() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    Ask(harness, reports, lambda: None).ask(conversation, turn, ())

    assert harness.asked == ["make it calm"]
    assert reports.reported == [Opened(conversation, "ses_1"), Sent(turn, "msg_1")]


def test_a_new_conversation_opens_on_its_own_model_or_the_default() -> None:
    default, chosen = ModelRef("openai", "gpt-5.5"), ModelRef("anthropic", "opus")
    harness = Harness()
    plain, picked = Conversation(), Conversation()
    picked.model = chosen
    ask = Ask(harness, Reports(), lambda: default)

    ask.ask(plain, plain.asked("hello"), ())
    ask.ask(picked, picked.asked("hi"), ())

    assert harness.openings == [Opening(None, default), Opening(None, chosen)]


def test_a_question_the_engine_refuses_is_reported_not_sent() -> None:
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    Ask(Harness(fails=EngineError("HTTP 500: busy")), reports, lambda: None).ask(
        conversation, turn, ()
    )

    assert reports.reported == [NotSent(turn, str(EngineError("HTTP 500: busy")))]


def test_a_question_asked_while_an_answer_runs_is_queued() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation(session="ses_1")

    Queue(harness, reports).queue(conversation, "and darker", ())

    assert harness.asked == ["and darker"]
    assert reports.reported == [Queued(conversation, "msg_1", "and darker")]


def test_a_question_sent_now_cuts_in_and_is_shown_waiting() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation(session="ses_1")

    Queue(harness, reports).send_now(conversation, "count to ten", ())

    assert harness.cut_in == ["count to ten"]
    assert reports.reported == [Queued(conversation, "msg_now", "count to ten")]


def test_a_queued_question_taken_back_is_withdrawn() -> None:
    harness = Harness()

    TakeBack(harness).take_back("ses_1", "msg_2")

    assert harness.withdrawn == ["msg_2"]


def test_stop_ends_the_answer() -> None:
    harness = Harness()

    Stop(harness).stop("ses_1")

    assert harness.stopped == 1
