"""The asking presenter decides what asking does, starts it off the main
loop, and shows what it reports on the Conversation. It draws nothing."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from thoth.conversations import (
    AskingChange,
    Conversation,
    LiveConversations,
    NotSent,
    Queued,
    Sent,
    State,
)
from thoth.engine import Attachment, FormAsked, Question, Stopped, Text
from thoth.ui.asking_presenter import AskingPresenter


class Jobs:
    def __init__(self) -> None:
        self.done: list[tuple[object, ...]] = []

    def ask(self, conversation: Conversation, turn, question: object) -> None:
        self.done.append(("ask", turn, turn.question))

    def queue(self, conversation: object, question: Question) -> None:
        self.done.append(("queue", conversation, question.text))

    def send_now(self, conversation: object, question: Question) -> None:
        self.done.append(("send_now", conversation, question.text))

    def take_back(self, session: str, message: str) -> None:
        self.done.append(("take_back", session, message))

    def stop(self, session: str | None) -> None:
        self.done.append(("stop", session))


def presenter(conversation: Conversation) -> tuple[AskingPresenter, Jobs]:
    jobs = Jobs()

    def at_once(work: Callable[[], object], done: Callable[[object], None]) -> None:
        done(work())

    return AskingPresenter(
        jobs,
        at_once,
        lambda: conversation,
        lambda _error: None,
    ), jobs


def test_a_question_asked_is_shown_then_sent() -> None:
    conversation = Conversation()
    subject, jobs = presenter(conversation)

    subject.ask(Question("make it calm"))

    turn = conversation.turns[-1]
    assert turn.question == "make it calm"
    assert jobs.done == [("ask", turn, "make it calm")]


def test_a_question_asked_with_pictures_shows_them_on_its_turn() -> None:
    conversation = Conversation()
    subject, _ = presenter(conversation)
    shot = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)

    subject.ask(Question("what is this?", (), (shot,)))

    assert conversation.turns[-1].attachments == (shot,)


def test_a_question_asked_while_an_answer_runs_is_queued() -> None:
    conversation = Conversation(session="ses_1")
    conversation.asked("make it calm")
    subject, jobs = presenter(conversation)

    subject.ask(Question("and darker"))

    assert len(conversation.turns) == 1
    assert jobs.done == [("queue", conversation, "and darker")]


def test_a_question_sent_now_cuts_in_on_the_conversation_on_screen() -> None:
    conversation = Conversation(session="ses_1")
    conversation.asked("count to sixty")
    subject, jobs = presenter(conversation)

    subject.send_now(Question("count to ten"))

    assert jobs.done == [("send_now", conversation, "count to ten")]


def test_a_queued_question_taken_back_leaves_the_conversation() -> None:
    conversation = Conversation(session="ses_1")
    conversation.queued("msg_2", "and darker")
    subject, jobs = presenter(conversation)

    assert subject.take_back("msg_2") == "and darker"
    assert conversation.waiting == []
    assert jobs.done == [("take_back", "ses_1", "msg_2")]


def test_a_message_already_gone_is_not_taken_back() -> None:
    subject, jobs = presenter(Conversation())

    assert subject.take_back("msg_9") == ""
    assert jobs.done == []


def test_stop_stops_the_answer() -> None:
    subject, jobs = presenter(Conversation())

    subject.stop()

    assert jobs.done == [("stop", None)]


def show(subject: AskingPresenter, change: AskingChange) -> bool:
    LiveConversations().opened(change)
    return subject.shown(change)


def test_a_sent_question_keeps_the_message_it_went_as() -> None:
    conversation = Conversation()
    turn = conversation.asked("make it calm")
    subject, _ = presenter(conversation)

    show(subject, Sent(turn, "msg_1"))

    assert turn.message == "msg_1"


def test_a_queued_message_waits_on_the_conversation_it_was_asked_in() -> None:
    asked_in, on_screen = Conversation(), Conversation()
    subject, _ = presenter(on_screen)

    show(subject, Queued(asked_in, "msg_2", "and darker"))

    assert [w.text for w in asked_in.waiting] == ["and darker"]
    assert on_screen.waiting == []


def test_a_question_sent_or_refused_is_settled_and_a_queued_one_is_not() -> None:
    """The window brings back its sidebar and Entry point once a question is
    settled."""
    conversation = Conversation()
    turn = conversation.asked("make it calm")
    subject, _ = presenter(conversation)

    assert show(subject, Sent(turn, "msg_1")) is True
    assert show(subject, NotSent(conversation.turns[-1], "HTTP 500: busy")) is True
    assert show(subject, Queued(conversation, "msg_2", "and darker")) is False


def test_a_question_not_sent_fails_its_own_turn_whatever_is_on_screen() -> None:
    """The person can open another Conversation before the Engine refuses."""
    asked_in, on_screen = Conversation(), Conversation()
    turn = asked_in.asked("make it calm")
    on_screen.asked("something else")
    subject, _ = presenter(on_screen)

    show(subject, NotSent(turn, "HTTP 500: busy"))

    assert (turn.state, turn.error) == (State.FAILED, "HTTP 500: busy")
    assert on_screen.turns[-1].state is not State.FAILED


def test_a_question_refused_while_its_answer_is_written_fails() -> None:
    """As on origin/dev: the Engine took it and began, then the send failed."""
    talk = Conversation()
    turn = talk.asked("make it calm")
    talk.apply(Text("ses_1", "Calmer"))
    subject, _ = presenter(talk)

    show(subject, NotSent(turn, "HTTP 500: busy"))

    assert (turn.state, turn.error) == (State.FAILED, "HTTP 500: busy")


def test_a_question_refused_after_its_answer_ended_fails_and_says_why() -> None:
    """The send timed out after the Engine had taken it, or Stop was pressed
    while it was on its way. Only a failed answer shows its error."""
    talk = Conversation()
    turn = talk.asked("make it calm")
    talk.apply(Stopped("ses_1"))
    subject, _ = presenter(talk)

    show(subject, NotSent(turn, "HTTP 500: busy"))

    assert (turn.state, turn.error) == (State.FAILED, "HTTP 500: busy")


def test_a_card_the_engine_opened_stays_when_the_send_then_fails() -> None:
    """The Engine took the question and waits on the card; the person can
    still answer it."""
    talk = Conversation()
    turn = talk.asked("list /etc")
    talk.apply(FormAsked("ses_1", "que_1", ()))
    subject, _ = presenter(talk)

    show(subject, NotSent(turn, "HTTP 500: busy"))

    assert (turn.state, turn.form) == (State.FAILED, FormAsked("ses_1", "que_1", ()))


def test_a_question_not_sent_says_when_it_ended() -> None:
    talk = Conversation()
    turn = talk.asked("make it calm")
    subject, _ = presenter(talk)

    show(subject, NotSent(turn, "HTTP 500: busy"))

    assert turn.finished is not None


def test_stop_pressed_while_a_new_conversation_opens_stops_it_once_it_has_an_id():
    """Each job runs on its own thread: Stop ran beside the opening ask, read
    no session and stopped nothing, and the answer ran on."""
    conversation = Conversation()
    jobs = Jobs()
    held: list[tuple[Callable[[], object], Callable[[object], None]]] = []
    subject = AskingPresenter(
        jobs,
        lambda work, done: held.append((work, done)),
        lambda: conversation,
        lambda _error: None,
    )
    subject.ask(Question("build me a timer"))
    subject.stop()
    assert len(held) == 1
    work, done = held.pop(0)
    done(work())
    conversation.session = "ses_1"
    while held:
        work, done = held.pop(0)
        done(work())
    assert jobs.done[-1] == ("stop", "ses_1")


def test_stop_pressed_after_the_id_but_before_the_question_is_sent_waits_for_it():
    """The session reaches the Screen before the Engine has the question;
    Stop there aborted an idle session and the answer ran on."""
    conversation = Conversation()
    jobs = Jobs()
    held: list[tuple[Callable[[], object], Callable[[object], None]]] = []
    subject = AskingPresenter(
        jobs,
        lambda work, done: held.append((work, done)),
        lambda: conversation,
        lambda _error: None,
    )
    subject.ask(Question("build me a timer"))
    work, done = held.pop(0)
    conversation.session = "ses_1"
    subject.stop()
    assert held == []
    done(work())
    while held:
        work, done = held.pop(0)
        done(work())
    assert [job[0] for job in jobs.done] == ["ask", "stop"]
