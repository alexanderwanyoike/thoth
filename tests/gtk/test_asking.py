"""Asking, as the window does it today: a question sent, one queued while an
answer runs, one sent now to cut in, a queued one taken back, and stop."""

from __future__ import annotations

from thoth.engine import Question

from .conftest import settle
from .test_side_by_side import app, asked


def test_a_question_asked_is_shown_and_sent_to_the_engine() -> None:
    stand_in, engine = app()

    stand_in.ask(Question("make it calm"))

    assert stand_in.conversation.turns[-1].question == "make it calm"
    assert settle(lambda: engine.sent == [("ses_1", "make it calm")])


def test_a_question_asked_while_an_answer_runs_is_queued() -> None:
    stand_in, engine = app()
    asked(stand_in, "make it calm")

    stand_in.ask(Question("and darker"))

    assert engine.sent[-1] == ("ses_1", "and darker")
    assert [waiting.text for waiting in stand_in.conversation.waiting] == ["and darker"]


def test_a_question_sent_now_cuts_in_on_the_answer() -> None:
    stand_in, engine = app()
    asked(stand_in, "make it calm")

    stand_in.send_now(Question("stop, count to ten"))

    assert engine.cut == ["ses_1"]


def test_a_queued_question_taken_back_is_withdrawn_from_the_engine() -> None:
    stand_in, engine = app()
    asked(stand_in, "make it calm")
    stand_in.ask(Question("and darker"))
    message = stand_in.conversation.waiting[-1].message

    assert stand_in.unqueue(message) == "and darker"
    assert settle(lambda: engine.withdrawn == [("ses_1", message)])


def test_stop_stops_the_answer_under_way() -> None:
    stand_in, engine = app()
    asked(stand_in, "make it calm")

    stand_in.stop()

    assert settle(lambda: engine.stopped == ["ses_1"])


def test_questions_waiting_for_the_first_id_go_to_that_conversation_in_order() -> None:
    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))

    stand_in.ask(Question("first"))
    stand_in.ask(Question("second"))
    stand_in.send_now(Question("third"))
    assert len(work) == 1
    while work:
        work.pop(0)()

    assert engine.sent == [("ses_1", text) for text in ("first", "second", "third")]
    assert engine.cut == ["ses_1"]
    assert stand_in.session == "ses_1"


def test_the_first_answer_reaches_its_conversation_before_send_returns() -> None:
    from thoth.engine import Text

    from .test_side_by_side import heard

    stand_in, engine = app()
    send = engine.send

    def heard_before_return(session, question):
        heard(stand_in, Text(session, "answer"))
        return send(session, question)

    engine.send = heard_before_return
    stand_in.ask(Question("question"))

    assert stand_in.conversation.turns[-1].answer == "answer"


def test_stop_uses_the_conversation_selected_when_pressed() -> None:
    stand_in, engine = app()
    asked(stand_in, "first")
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))

    stand_in.stop()
    stand_in.new_conversation()
    asked(stand_in, "second")
    work.pop(0)()

    assert engine.stopped == ["ses_1"]
    assert stand_in.session == "ses_2"


def test_a_later_question_cannot_overtake_one_waiting_for_the_first_id() -> None:
    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))

    stand_in.ask(Question("first"))
    stand_in.ask(Question("second"))
    work.pop(0)()
    stand_in.ask(Question("third"))

    assert len(work) == 1
    while work:
        work.pop(0)()
    assert engine.sent == [("ses_1", text) for text in ("first", "second", "third")]


def test_a_first_creation_failure_does_not_discard_a_waiting_question() -> None:
    from osiris.platform import HttpError

    from thoth.conversations import State

    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    start = engine.start

    def fail_once(*args, **kwargs):
        engine.start = start
        raise HttpError(500, "busy")

    engine.start = fail_once
    stand_in.ask(Question("first"))
    stand_in.ask(Question("second"))
    while work:
        work.pop(0)()

    assert engine.sent == [("ses_1", "second")]
    assert stand_in.session == "ses_1"
    first, second = stand_in.conversation.turns
    assert (first.question, first.state) == ("first", State.FAILED)
    assert second.question == "second"


def test_a_queue_failure_does_not_hold_up_a_later_question() -> None:
    from osiris.platform import HttpError

    stand_in, engine = app()
    asked(stand_in, "first")
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    send = engine.send

    def fail_once(*args, **kwargs):
        engine.send = send
        raise HttpError(500, "busy")

    engine.send = fail_once
    stand_in.ask(Question("second"))
    stand_in.ask(Question("third"))
    while work:
        work.pop(0)()

    assert stand_in.problem == "HTTP 500: busy"
    assert engine.sent == [("ses_1", "first"), ("ses_1", "third")]


def test_model_choice_uses_the_conversation_selected_when_chosen() -> None:
    from thoth.engine import ModelRef
    from thoth.settings import Models

    stand_in, engine = app()
    stand_in.models = Models(None, None)
    asked(stand_in, "first")
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    model = ModelRef("openai", "test-model")

    stand_in.choose_model(model)
    stand_in.new_conversation()
    asked(stand_in, "second")
    work.pop(0)()

    assert engine.switched == [("ses_1", model)]
    assert stand_in.session == "ses_2"


def test_a_chosen_model_is_in_play_on_the_conversation_once_switched() -> None:
    """Review of PR 197: the model button and the effort panel read it
    there."""
    from thoth.engine import ModelRef
    from thoth.settings import Models

    stand_in, _ = app()
    stand_in.models = Models(None, None)
    asked(stand_in, "first")
    talk = stand_in.conversation
    model = ModelRef("openai", "test-model", "low")

    stand_in.choose_model(model)

    assert talk.model_in_play(None) == model


def test_a_model_the_engine_could_not_switch_to_is_not_in_play() -> None:
    """Review of PR 197: the window showed the new level while the session
    stayed on the old one."""
    from thoth.engine import ModelRef
    from thoth.settings import Models

    stand_in, engine = app()
    stand_in.models = Models(None, None)
    asked(stand_in, "first")
    talk = stand_in.conversation

    def refused(_session: str, _model: ModelRef) -> None:
        raise OSError("refused")

    engine.switch_model = refused

    stand_in.choose_model(ModelRef("openai", "test-model", "low"))

    assert talk.model_in_play(None) is None


def test_a_waiting_question_starts_its_own_answer_if_the_first_ends() -> None:
    from thoth.conversations import State
    from thoth.engine import Finished, Text

    from .test_side_by_side import heard

    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    stand_in.ask(Question("first"))
    original = stand_in.conversation
    stand_in.ask(Question("second"))
    send = engine.send

    def finish_first(session, question):
        message = send(session, question)
        if question.text == "first":
            stand_in.new_conversation()
            heard(stand_in, Finished(session))
        return message

    engine.send = finish_first
    while work:
        work.pop(0)()

    assert stand_in.backgrounded == {"ses_1": original}
    first, second = original.turns
    assert (first.question, first.state) == ("first", State.DONE)
    assert second.question == "second"
    heard(stand_in, Text("ses_1", "second answer"))
    assert second.answer == "second answer"


def test_a_question_already_on_its_way_keeps_the_conversation_off_screen() -> None:
    from thoth.engine import Delivered, Finished, Text

    from .test_side_by_side import heard

    stand_in, engine = app()
    original = asked(stand_in, "first")
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    stand_in.ask(Question("second"))
    heard(stand_in, Finished("ses_1"))
    stand_in.new_conversation()
    while work:
        work.pop(0)()

    assert engine.sent[-1] == ("ses_1", "second")
    heard(stand_in, Delivered("ses_1", "msg_2"))
    heard(stand_in, Text("ses_1", "second answer"))
    assert original.turns[-1].question == "second"
    assert original.turns[-1].answer == "second answer"


def test_stop_pressed_before_the_first_id_uses_it_when_the_job_runs() -> None:
    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))

    stand_in.ask(Question("first"))
    stand_in.stop()
    while work:
        work.pop(0)()

    assert engine.stopped == ["ses_1"]


def test_a_question_submitted_while_idle_is_queued_if_an_earlier_one_starts() -> None:
    from thoth.engine import Finished

    from .test_side_by_side import heard

    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    stand_in.ask(Question("first"))
    stand_in.ask(Question("second"))
    send = engine.send

    def finish_first(session, question):
        message = send(session, question)
        if question.text == "first":
            heard(stand_in, Finished(session))
            stand_in.ask(Question("third"))
        return message

    engine.send = finish_first
    while work:
        work.pop(0)()

    assert engine.sent == [("ses_1", text) for text in ("first", "second", "third")]
    assert [turn.question for turn in stand_in.conversation.turns] == [
        "first",
        "second",
    ]
    assert [waiting.text for waiting in stand_in.conversation.waiting] == ["third"]
