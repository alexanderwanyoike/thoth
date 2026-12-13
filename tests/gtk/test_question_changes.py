"""Going back to before a question asks the person first, and needs the
Conversation to be at the Engine."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

import pytest

from thoth.conversations import Conversation
from thoth.ui import question_changes
from thoth.ui.question_changes import QuestionChanges


def changes(session: str | None) -> tuple[QuestionChanges, list[str], Conversation]:
    """The changes of a Conversation asked to make it calm, over a going-back
    job that records the message it went back from."""
    gone_back: list[str] = []
    talk = Conversation()
    talk.asked("make it calm").message = "msg_1"

    def go_back(_session: str, message: str, _questions: int) -> None:
        gone_back.append(message)

    def queued(_work: Callable[[], object], _done: Callable[[object], None]) -> None:
        _work()

    return (
        QuestionChanges(
            SimpleNamespace(),
            SimpleNamespace(go_back=go_back),
            SimpleNamespace(
                conversation=talk,
                session=session,
                window=lambda: None,
                background=queued,
                ask=lambda _question: None,
                back_to=lambda _session: None,
            ),
        ),
        gone_back,
        talk,
    )


def test_a_conversation_not_yet_at_the_engine_does_not_go_back() -> None:
    going, gone_back, talk = changes(None)
    going.go_back(talk.turns[-1])
    assert gone_back == []


@pytest.mark.parametrize(("response", "gone"), [("back", ["msg_1"]), ("cancel", [])])
def test_going_back_asks_first_and_goes_back_only_on_yes(
    monkeypatch: pytest.MonkeyPatch, response: str, gone: list[str]
) -> None:
    handlers: list[Callable[[object, str], None]] = []

    class Dialog:
        def connect(self, _signal: str, handler: Callable[[object, str], None]) -> None:
            handlers.append(handler)

        def present(self, _parent: object) -> None:
            pass

    monkeypatch.setattr(question_changes, "going_back_dialog", lambda _view: Dialog())
    going, gone_back, talk = changes("ses_1")
    going.ask_to_go_back(talk.turns[-1])
    (answered,) = handlers
    answered(None, response)
    assert gone_back == gone


def test_trying_again_sends_the_question_with_its_pictures() -> None:
    from pathlib import Path

    from thoth.engine import Attachment, Question
    from thoth.programs import BackOutcome, WentBack

    shot = Attachment("a1", "image/png", "shot.png", Path("/kept/ses_1/a1"), 4)
    talk = Conversation()
    turn = talk.asked("what is this?", (shot,))
    turn.message = "msg_1"
    asked: list[Question] = []
    window = SimpleNamespace(refresh=lambda: None, draft=lambda _text: None)

    QuestionChanges(
        SimpleNamespace(),
        SimpleNamespace(go_back=lambda *_: WentBack(BackOutcome.WENT_BACK, past=[])),
        SimpleNamespace(
            conversation=talk,
            session="ses_1",
            window=lambda: window,
            background=lambda work, done: done(work()),
            ask=asked.append,
            back_to=lambda _session: None,
        ),
    ).go_back(turn, again=True)

    assert asked == [Question("what is this?", (), (shot,))]
