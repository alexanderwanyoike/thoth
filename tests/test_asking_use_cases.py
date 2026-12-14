"""Asking is five use cases in the conversations module, each a command with
one method. Each reports what happened, for the window to show."""

from pathlib import Path

import pytest

from tests.every_pick import EVERY_PICK
from thoth.conversations import (
    Ask,
    Conversation,
    NoKeptCopy,
    NotSent,
    Opened,
    Queue,
    Queued,
    Sent,
    Stop,
    TakeBack,
)
from thoth.engine import Attachment, AttachmentRefused, EngineError, Question
from thoth.picker import Entry, Reference


class Harness:
    def __init__(self, fails: Exception | None = None) -> None:
        self.fails = fails
        self.asked: list[str] = []
        self.questions: list[Question] = []
        self.cut_in: list[str] = []
        self.attachments: list[Attachment] = []
        self.withdrawn: list[str] = []
        self.stopped = 0
        #: Where the Harness follows each Conversation, as it moves.
        self.folders: dict[str, Path] = {}

    def known_folder(self, session: str) -> Path | None:
        return self.folders.get(session)

    def ask(
        self,
        session: str | None,
        question: Question,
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
        self.asked.append(question.text)
        self.questions.append(question)
        self.attachments.extend(question.attachments)
        return session, f"msg_{len(self.asked)}"

    def send_now(self, session: str, question: Question) -> str:
        self.cut_in.append(question.text)
        self.attachments.extend(question.attachments)
        return "msg_now"

    def withdraw(self, session: str, message: str) -> None:
        self.withdrawn.append(message)

    def as_stills(self, attachment: Attachment) -> bool:
        return attachment.kind == "video"

    def stop(self, session: str | None) -> None:
        self.stopped += 1


KEPT = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)
#: What a sender on the socket could claim: a kept id with another path, or
#: an id the store never gave.
CLAIMED = Attachment("a1", "image/png", "shot.png", Path("/etc/shadow"), 4)
FORGED = Attachment("a2", "image/png", "shot.png", Path("/etc/shadow"), 4)
#: Where the store keeps KEPT once it is sent.
MOVED = Attachment("a1", "image/png", "shot.png", Path("/kept/ses_1/a1"), 4)


class Copies:
    def __init__(self) -> None:
        #: Each sent message's attachments, with its Conversation.
        self.sent_with: list[tuple[str, str, tuple[Attachment, ...]]] = []
        #: The Conversation each kept copy was looked for in.
        self.looked_in: list[str | None] = []

    def sent(
        self, session: str, message: str, attached: tuple[Attachment, ...]
    ) -> tuple[Attachment, ...]:
        self.sent_with.append((session, message, attached))
        return tuple(MOVED for _ in attached)

    def kept_copy(
        self, sent: Attachment, session: str | None = "not told"
    ) -> Attachment:
        self.looked_in.append(session)
        if sent.id == KEPT.id:
            return KEPT
        raise NoKeptCopy(f"Attach {sent.name} again: Thoth has no copy of it")


class Reports:
    def __init__(self) -> None:
        self.reported: list[object] = []

    def report(self, change: object) -> None:
        self.reported.append(change)


def test_a_question_asked_is_sent_and_its_message_reported() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    Ask(harness, reports, Copies(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("make it calm")
    )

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

    Ask(harness, reports, Copies(), Stills(), picks).ask(
        conversation, turn, Question("@id_ed25519", (SECRET,))
    )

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
        Ask(harness, Reports(), Copies(), Stills(), picks).ask(
            conversation, turn, Question("@main.py", (SECRET,))
        )
    else:
        with pytest.raises(ValueError):
            getattr(Queue(harness, Reports(), Copies(), picks), call)(
                conversation, Question("@main.py", (SECRET,))
            )

    assert picks.folders == [Path("/home/tester/Code/timer")]


@pytest.mark.parametrize("call", ("queue", "send_now"))
def test_a_queued_pick_at_offers_nowhere_is_refused(call: str) -> None:
    conversation = Conversation(session="ses_1", folder=Path("/home/tester"))
    harness = Harness()

    with pytest.raises(ValueError, match=r"^Pick id_ed25519 again with @"):
        getattr(Queue(harness, Reports(), Copies(), Picks()), call)(
            conversation, Question("and this?", (SECRET,))
        )

    assert harness.asked == []


def test_a_question_the_engine_refuses_is_reported_not_sent() -> None:
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    Ask(
        Harness(fails=EngineError("HTTP 500: busy")),
        reports,
        Copies(),
        Stills(),
        EVERY_PICK,
    ).ask(conversation, turn, Question("make it calm"))

    assert reports.reported == [NotSent(turn, str(EngineError("HTTP 500: busy")))]


def test_a_question_with_a_refused_attachment_shows_why_on_its_turn() -> None:
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("what is this?")
    refused = AttachmentRefused("GPT-5 cannot see pictures.")

    Ask(Harness(fails=refused), reports, Copies(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?")
    )

    assert reports.reported == [NotSent(turn, "GPT-5 cannot see pictures.")]


def test_a_question_asked_while_an_answer_runs_is_queued() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation(session="ses_1")

    Queue(harness, reports, Copies(), EVERY_PICK).queue(
        conversation, Question("and darker")
    )

    assert harness.asked == ["and darker"]
    assert reports.reported == [Queued(conversation, "msg_1", "and darker")]


def test_a_question_sent_now_cuts_in_and_is_shown_waiting() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation(session="ses_1")

    Queue(harness, reports, Copies(), EVERY_PICK).send_now(
        conversation, Question("count to ten")
    )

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


def test_a_question_sends_the_stores_copy_not_the_path_it_claims() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(harness, reports, Copies(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (CLAIMED,))
    )

    assert harness.attachments == [KEPT]


def test_a_question_with_an_attachment_thoth_did_not_keep_is_not_sent() -> None:
    harness, reports = Harness(), Reports()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(harness, reports, Copies(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (FORGED,))
    )

    assert harness.asked == []
    assert reports.reported == [
        NotSent(turn, "Attach shot.png again: Thoth has no copy of it")
    ]


@pytest.mark.parametrize("send", ("queue", "send_now"))
def test_a_waiting_question_sends_only_the_stores_copies(send: str) -> None:
    harness = Harness()
    queue = Queue(harness, Reports(), Copies(), EVERY_PICK)
    conversation = Conversation(session="ses_1")

    getattr(queue, send)(conversation, Question("and this", (), (CLAIMED,)))
    with pytest.raises(ValueError, match=r"^Attach shot\.png again"):
        getattr(queue, send)(conversation, Question("and that", (), (FORGED,)))

    assert harness.attachments == [KEPT]


def test_an_unrelated_error_while_asking_is_not_taken_for_a_refusal() -> None:
    """Only a refused or a missing attachment is the person's to fix by
    sending again; anything else is a fault and goes on up."""
    conversation = Conversation()
    turn = conversation.asked("make it calm")

    with pytest.raises(ValueError, match=r"^bad reply$"):
        Ask(
            Harness(fails=ValueError("bad reply")),
            Reports(),
            Copies(),
            Stills(),
            EVERY_PICK,
        ).ask(conversation, turn, Question("make it calm"))


def test_a_sent_questions_pictures_are_kept_with_its_message() -> None:
    """The store drops unsent copies after a day; a past Conversation must
    still show what was sent."""
    harness, copies = Harness(), Copies()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(harness, Reports(), copies, Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (CLAIMED,))
    )

    assert copies.sent_with == [("ses_1", "msg_1", (KEPT,))]


def test_a_question_with_no_pictures_keeps_nothing() -> None:
    harness, copies = Harness(), Copies()
    conversation = Conversation()
    turn = conversation.asked("hello")

    Ask(harness, Reports(), copies, Stills(), EVERY_PICK).ask(
        conversation, turn, Question("hello")
    )

    assert copies.sent_with == []


def test_a_question_not_sent_keeps_nothing() -> None:
    copies = Copies()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(
        Harness(fails=EngineError("HTTP 500: down")),
        Reports(),
        copies,
        Stills(),
        EVERY_PICK,
    ).ask(conversation, turn, Question("what is this?", (), (KEPT,)))

    assert copies.sent_with == []


@pytest.mark.parametrize(
    ("call", "message"), (("queue", "msg_1"), ("send_now", "msg_now"))
)
def test_a_question_sent_while_osiris_works_keeps_its_pictures(
    call: str, message: str
) -> None:
    copies = Copies()
    conversation = Conversation(session="ses_1")

    getattr(Queue(Harness(), Reports(), copies, EVERY_PICK), call)(
        conversation, Question("and this?", (), (KEPT,))
    )

    assert copies.sent_with == [("ses_1", message, (KEPT,))]


class CopiesThatCannotBeKept(Copies):
    def sent(
        self, session: str, message: str, attached: tuple[Attachment, ...]
    ) -> None:
        raise OSError("No space left on device")


def test_a_question_whose_pictures_cannot_be_kept_is_still_reported_sent() -> None:
    """The Engine has it: showing it as not sent would have the person send
    it twice."""
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(Harness(), reports, CopiesThatCannotBeKept(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (KEPT,))
    )

    sent = reports.reported[-1]
    assert isinstance(sent, Sent)
    assert (sent.turn, sent.message) == (turn, "msg_1")


@pytest.mark.parametrize(
    ("call", "message"), (("queue", "msg_1"), ("send_now", "msg_now"))
)
def test_a_queued_question_whose_pictures_cannot_be_kept_is_still_queued(
    call: str, message: str
) -> None:
    reports = Reports()
    conversation = Conversation(session="ses_1")

    getattr(Queue(Harness(), reports, CopiesThatCannotBeKept(), EVERY_PICK), call)(
        conversation, Question("and this?", (), (KEPT,))
    )

    assert reports.reported == [Queued(conversation, message, "and this?")]


def test_a_sent_question_reports_where_its_pictures_are_kept() -> None:
    """The turn on screen must point at the kept copy, not the moved one."""
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(Harness(), reports, Copies(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (KEPT,))
    )

    assert reports.reported[-1] == Sent(turn, "msg_1", (MOVED,))


def test_a_question_whose_pictures_cannot_be_kept_reports_them_as_sent() -> None:
    """Unsent, the copies stay a day; that is where the turn can find them."""
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("what is this?")

    Ask(Harness(), reports, CopiesThatCannotBeKept(), Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (KEPT,))
    )

    assert reports.reported[-1] == Sent(turn, "msg_1", (KEPT,))


@pytest.mark.parametrize("session", (None, "ses_1"))
def test_a_questions_pictures_are_looked_for_in_its_conversation(
    session: str | None,
) -> None:
    copies = Copies()
    conversation = Conversation(session=session)
    turn = conversation.asked("what is this?")

    Ask(Harness(), Reports(), copies, Stills(), EVERY_PICK).ask(
        conversation, turn, Question("what is this?", (), (KEPT,))
    )

    assert copies.looked_in == [session]


@pytest.mark.parametrize("call", ("queue", "send_now"))
def test_a_queued_questions_pictures_are_looked_for_in_its_conversation(
    call: str,
) -> None:
    copies = Copies()

    getattr(Queue(Harness(), Reports(), copies, EVERY_PICK), call)(
        Conversation(session="ses_1"), Question("and this?", (), (KEPT,))
    )

    assert copies.looked_in == ["ses_1"]


VIDEO = Attachment("v1", "video/webm", "bug.webm", Path("/kept/v1"), 9)


class VideoCopies(Copies):
    def kept_copy(
        self, sent: Attachment, session: str | None = "not told"
    ) -> Attachment:
        return VIDEO if sent.id == VIDEO.id else super().kept_copy(sent, session)


class Stills:
    """Two stills of an 83 second video, written where it is told."""

    def __init__(self, fails: bool = False) -> None:
        self.fails = fails
        self.made_from: list[Path] = []

    def stills(self, video: Path, into: Path):
        from thoth.media import NoStills, Still

        if self.fails:
            raise NoStills("unreadable")
        self.made_from.append(video)
        made = (
            Still(into / "still-01.jpg", 20.75),
            Still(into / "still-02.jpg", 62.25),
        )
        for still in made:
            still.path.write_bytes(b"jpeg")
        return 83.0, made


def test_a_video_the_engine_takes_as_stills_goes_as_its_stills() -> None:
    """Card 7: opencode gives the model no video. The model gets stills and a
    line that says what they are; the person's turn keeps the video."""
    harness, copies, stills = Harness(), VideoCopies(), Stills()
    conversation = Conversation()
    turn = conversation.asked("what happens here?")

    Ask(harness, Reports(), copies, stills, EVERY_PICK).ask(
        conversation, turn, Question("what happens here?", (), (VIDEO,))
    )

    (question,) = harness.questions
    assert stills.made_from == [VIDEO.path]
    assert [(a.mime, a.name) for a in question.attachments] == [
        ("image/jpeg", "bug.webm at 0:20"),
        ("image/jpeg", "bug.webm at 1:02"),
    ]
    assert question.notes == (
        "bug.webm is a video 1:23 long. Osiris sent it as 2 stills, at 0:20 and 1:02.",
    )
    assert copies.sent_with == [("ses_1", "msg_1", (VIDEO,))]


def test_a_video_with_no_stills_is_not_sent() -> None:
    reports = Reports()
    conversation = Conversation()
    turn = conversation.asked("what happens here?")

    Ask(Harness(), reports, VideoCopies(), Stills(fails=True), EVERY_PICK).ask(
        conversation, turn, Question("what happens here?", (), (VIDEO,))
    )

    assert reports.reported == [
        NotSent(turn, "Osiris could not take stills from bug.webm.")
    ]


def test_one_still_is_named_alone_and_long_videos_show_hours() -> None:
    """Written after the code."""
    from thoth.conversations.application.stills_question import clock

    assert clock(3723.4) == "1:02:03"
    assert clock(5.9) == "0:05"

    class OneStill(Stills):
        def stills(self, video: Path, into: Path):
            length, made = super().stills(video, into)
            return length, made[:1]

    harness = Harness()
    conversation = Conversation()
    Ask(harness, Reports(), VideoCopies(), OneStill(), EVERY_PICK).ask(
        conversation,
        conversation.asked("what is this?"),
        Question("what is this?", (), (VIDEO,)),
    )

    assert harness.questions[0].notes == (
        "bug.webm is a video 1:23 long. Osiris sent it as 1 still, at 0:20.",
    )


def test_the_same_video_twice_in_one_question_goes_as_stills_twice() -> None:
    """Review of #198: each video's stills folder was named by its id, so a
    question naming one video twice failed with the folder already there."""
    harness, stills = Harness(), Stills()
    conversation = Conversation()
    turn = conversation.asked("compare")

    Ask(harness, Reports(), VideoCopies(), stills, EVERY_PICK).ask(
        conversation, turn, Question("compare", (), (VIDEO, VIDEO))
    )

    (question,) = harness.questions
    assert len(question.attachments) == 4
