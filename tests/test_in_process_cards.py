"""Answering a form card in the service."""

from types import SimpleNamespace

from thoth.conversations import (
    Conversation,
    FormResolved,
    FormSubmitting,
    LiveConversations,
)
from thoth.engine import FormAsked
from thoth.way_in.in_process_cards import InProcessCards

FORM = FormAsked("ses_1", "que_1", ())


def _times_out(_form, _answers):
    raise TimeoutError("the Engine took too long")


def _cards(report, restore):
    return InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(answer=_times_out),
        SimpleNamespace(),
        restore,
        report,
    )


def test_a_form_answer_that_fails_on_its_way_asks_the_engine_what_still_waits():
    """A late reply can come after the Engine took the answer, so only the
    Engine can say whether the card should come back."""
    reported: list[object] = []
    restored: list[str] = []
    why = _cards(reported.append, restored.append).answer_form(FORM, {})
    assert why == "the Engine took too long"
    assert reported == [FormSubmitting("ses_1", "que_1"), FormResolved(FORM, None)]
    assert restored == ["ses_1"]


def _talk() -> tuple[Conversation, LiveConversations]:
    live = LiveConversations()
    talk = Conversation()
    talk.asked("plan a trip")
    live.keep("ses_1", talk)
    live.apply(FORM)
    return talk, live


def test_the_card_comes_back_when_the_engine_still_waits_on_the_form() -> None:
    talk, live = _talk()
    _cards(live.apply, lambda _session: live.apply(FORM)).answer_form(FORM, {})
    assert talk.turns[-1].form == FORM
    assert talk.waits_for_person


def test_the_card_stays_away_when_the_engine_took_the_answer() -> None:
    talk, live = _talk()
    _cards(live.apply, lambda _session: None).answer_form(FORM, {})
    assert talk.turns[-1].form is None
    assert not talk.waits_for_person
