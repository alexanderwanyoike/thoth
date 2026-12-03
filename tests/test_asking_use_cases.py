"""Asking is five use cases in the conversations module, each a command with
one method. Each reports what happened, for the window to show."""

from osiris.platform import HttpError

from thoth.conversation import Conversation
from thoth.conversations import (
    Ask,
    NotSent,
    Queue,
    Queued,
    SendNow,
    Sent,
    Stop,
    TakeBack,
)


class Harness:
    def __init__(self, fails: HttpError | None = None) -> None:
        self.fails = fails
        self.asked: list[str] = []
        self.cut_in: list[str] = []
        self.withdrawn: list[str] = []
        self.stopped = 0

    def ask(self, text: str, references: tuple[object, ...] = ()) -> str:
        if self.fails is not None:
            raise self.fails
        self.asked.append(text)
        return f"msg_{len(self.asked)}"

    def send_now(self, text: str, references: tuple[object, ...] = ()) -> str:
        self.cut_in.append(text)
        return "msg_now"

    def withdraw(self, message: str) -> None:
        self.withdrawn.append(message)

    def stop(self) -> None:
        self.stopped += 1


class Reports:
    def __init__(self) -> None:
        self.reported: list[object] = []

    def report(self, change: object) -> None:
        self.reported.append(change)


def test_a_question_asked_is_sent_and_its_message_reported() -> None:
    harness, reports = Harness(), Reports()
    turn = Conversation().asked("make it calm")

    Ask(harness, reports).ask(turn, "make it calm", ())

    assert harness.asked == ["make it calm"]
    assert reports.reported == [Sent(turn, "msg_1")]


def test_a_question_the_engine_refuses_is_reported_not_sent() -> None:
    reports = Reports()
    turn = Conversation().asked("make it calm")

    Ask(Harness(fails=HttpError(500, "busy")), reports).ask(turn, "make it calm", ())

    assert reports.reported == [NotSent(turn, str(HttpError(500, "busy")))]


def test_a_question_asked_while_an_answer_runs_is_queued() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation()

    Queue(harness, reports).queue(conversation, "and darker", ())

    assert harness.asked == ["and darker"]
    assert reports.reported == [Queued(conversation, "msg_1", "and darker")]


def test_a_question_sent_now_cuts_in_and_is_shown_waiting() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation()

    SendNow(harness, reports).send_now(conversation, "count to ten", ())

    assert harness.cut_in == ["count to ten"]
    assert reports.reported == [Queued(conversation, "msg_now", "count to ten")]


def test_a_queued_question_taken_back_is_withdrawn() -> None:
    harness = Harness()

    TakeBack(harness).take_back("msg_2")

    assert harness.withdrawn == ["msg_2"]


def test_stop_ends_the_answer() -> None:
    harness = Harness()

    Stop(harness).stop()

    assert harness.stopped == 1
