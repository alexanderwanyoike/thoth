"""Answering a form card in the service."""

from types import SimpleNamespace

from thoth.conversations import FormResolved, FormSubmitting
from thoth.engine import FormAsked
from thoth.way_in.in_process_cards import InProcessCards

FORM = FormAsked("ses_1", "que_1", ())


def test_a_form_answer_that_fails_on_its_way_brings_the_card_back() -> None:
    """A read time-out is not an HTTP error: the card was marked submitting
    and never resolved, so it went and did not come back, and the Engine
    waited on the form until Stop."""
    reported: list[object] = []

    def times_out(_form, _answers):
        raise TimeoutError("the Engine took too long")

    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(answer=times_out),
        SimpleNamespace(),
        lambda _session: None,
        reported.append,
    )
    why = cards.answer_form(FORM, {})
    assert why == "the Engine took too long"
    # Not refused: the Engine may have taken it before the reply was late,
    # and it says so itself; until then the form is asked again.
    assert reported == [
        FormSubmitting("ses_1", "que_1"),
        FormResolved(FORM, None),
        FORM,
    ]


def test_after_a_failed_form_answer_the_conversation_shows_the_card_again() -> None:
    """Resolving it as answered left the turn with no card and nothing
    waiting for the person, while the Engine still waited on the form."""
    from thoth.conversations import Conversation, LiveConversations

    live = LiveConversations()
    talk = Conversation()
    talk.asked("plan a trip")
    live.keep("ses_1", talk)
    live.apply(FORM)

    def times_out(_form, _answers):
        raise TimeoutError("the Engine took too long")

    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(answer=times_out),
        SimpleNamespace(),
        lambda _session: None,
        live.apply,
    )
    cards.answer_form(FORM, {})
    assert talk.turns[-1].form == FORM
    assert talk.waits_for_person
