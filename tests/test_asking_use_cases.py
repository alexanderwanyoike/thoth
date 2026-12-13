"""Asking is five use cases in the conversations module, each a command with
one method. Each reports what happened, for the window to show."""

from pathlib import Path

import pytest
from osiris.platform import HttpError

from tests.every_pick import EVERY_PICK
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
from thoth.picker import Entry, Reference


class Harness:
    def __init__(self, fails: Exception | None = None) -> None:
        self.fails = fails
        self.asked: list[str] = []
        self.cut_in: list[str] = []
        self.withdrawn: list[str] = []
        self.stopped = 0
        #: Where the Harness follows each Conversation, as it moves.
        self.folders: dict[str, Path] = {}

    def known_folder(self, session: str) -> Path | None:
        return self.folders.get(session)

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

    Ask(harness, reports, EVERY_PICK).ask(conversation, turn, ())

    assert harness.asked == ["make it calm"]
    assert reports.reported == [Opened(conversation, "ses_1"), Sent(turn, "msg_1")]


SECRET = Reference(
    Entry("file", "/home/tester/.ssh/id_ed25519", "id_ed25519", ""), 0, 11
)


class Picks:
    """Refuses every pick, and keeps the folder it was asked about."""

    def __init__(self) -> None:
        self.folders: list[Path | None] = []

    def unpicked(self, references, folder):
        self.folders.append(folder)
        return references[0] if references else None


def test_a_pick_at_offers_nowhere_is_reported_not_sent() -> None:
    """The person sees why, and can ask again without it."""
    conversation = Conversation(folder=Path("/home/tester/Code/timer"))
    turn = conversation.asked("@id_ed25519")
    reports, harness, picks = Reports(), Harness(), Picks()

    Ask(harness, reports, picks).ask(conversation, turn, (SECRET,))

    assert reports.reported == [
        NotSent(turn, "Pick id_ed25519 again with @: it is not offered here.")
    ]
    assert harness.asked == []
    assert picks.folders == [Path("/home/tester/Code/timer")]


@pytest.mark.parametrize("call", ("ask", "queue", "send_now"))
def test_picks_are_held_to_the_folder_a_conversation_moved_to(call: str) -> None:
    """A Conversation started at home moves into the Program it made; @ then
    offers that Program's files, so they are checked there."""
    conversation = Conversation(session="ses_1")
    harness, picks = Harness(), Picks()
    harness.folders["ses_1"] = Path("/home/tester/Code/timer")

    if call == "ask":
        turn = conversation.asked("@main.py")
        Ask(harness, Reports(), picks).ask(conversation, turn, (SECRET,))
    else:
        with pytest.raises(ValueError):
            getattr(Queue(harness, Reports(), picks), call)(
                conversation, "@main.py", (SECRET,)
            )

    assert picks.folders == [Path("/home/tester/Code/timer")]


@pytest.mark.parametrize("call", ("queue", "send_now"))
def test_a_queued_pick_at_offers_nowhere_is_refused(call: str) -> None:
    conversation = Conversation(session="ses_1", folder=Path("/home/tester"))
    harness = Harness()

    with pytest.raises(ValueError, match=r"^Pick id_ed25519 again with @"):
        getattr(Queue(harness, Reports(), Picks()), call)(
            conversation, "and this?", (SECRET,)
        )

    assert harness.asked == []


def test_a_question_the_engine_refuses_is_reported_not_sent() -> None:
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    Ask(Harness(fails=HttpError(500, "busy")), reports, EVERY_PICK).ask(
        conversation, turn, ()
    )

    assert reports.reported == [NotSent(turn, str(HttpError(500, "busy")))]


def test_a_question_asked_while_an_answer_runs_is_queued() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation(session="ses_1")

    Queue(harness, reports, EVERY_PICK).queue(conversation, "and darker", ())

    assert harness.asked == ["and darker"]
    assert reports.reported == [Queued(conversation, "msg_1", "and darker")]


def test_a_question_sent_now_cuts_in_and_is_shown_waiting() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation(session="ses_1")

    Queue(harness, reports, EVERY_PICK).send_now(conversation, "count to ten", ())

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
