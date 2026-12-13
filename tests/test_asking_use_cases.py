"""Asking is five use cases in the conversations module, each a command with
one method. Each reports what happened, for the window to show."""

from osiris.platform import HttpError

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
from thoth.engine import ReferenceRefused


class Harness:
    def __init__(self, fails: Exception | None = None) -> None:
        self.fails = fails
        self.asked: list[str] = []
        self.cut_in: list[str] = []
        self.withdrawn: list[str] = []
        self.stopped = 0

    def ask(
        self,
        session: str | None,
        text: str,
        references: tuple[object, ...] = (),
        *,
        directory=None,
        opened=None,
    ) -> tuple[str, str]:
        if self.fails is not None:
            raise self.fails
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

    Ask(harness, reports).ask(conversation, turn, ())

    assert harness.asked == ["make it calm"]
    assert reports.reported == [Opened(conversation, "ses_1"), Sent(turn, "msg_1")]


def test_a_picked_file_outside_the_folder_is_reported_not_sent() -> None:
    """The person sees why, and can ask again without it."""
    conversation = Conversation()
    turn = conversation.asked("@id_ed25519")
    reports = Reports()
    refused = ReferenceRefused("id_ed25519 is not in /home/tester")

    Ask(Harness(fails=refused), reports).ask(conversation, turn, ())

    assert reports.reported == [NotSent(turn, "id_ed25519 is not in /home/tester")]


def test_a_question_the_engine_refuses_is_reported_not_sent() -> None:
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    Ask(Harness(fails=HttpError(500, "busy")), reports).ask(conversation, turn, ())

    assert reports.reported == [NotSent(turn, str(HttpError(500, "busy")))]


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
