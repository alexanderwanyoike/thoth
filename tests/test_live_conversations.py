from thoth.conversations import Conversation, LiveConversations
from thoth.engine import Abilities, Text


def test_a_change_reaches_its_conversation_without_a_screen() -> None:
    live = LiveConversations()
    first, second = Conversation(), Conversation()
    first.asked("first")
    second.asked("second")
    live.keep("ses_1", first)
    live.keep("ses_2", second)

    live.apply(Text("ses_2", "answer"))

    assert live.get("ses_1") is first
    assert first.turns[-1].answer == ""
    assert live.get("ses_2") is second
    assert second.turns[-1].answer == "answer"


def test_form_results_do_not_replace_a_newer_waiting_card() -> None:
    from thoth.conversations import FormResolved, FormSubmitting
    from thoth.engine import FormAsked

    live = LiveConversations()
    talk = Conversation()
    turn = talk.asked("question")
    live.keep("ses_1", talk)
    old = FormAsked("ses_1", "old", ())
    new = FormAsked("ses_1", "new", ())

    live.apply(old)
    live.apply(FormSubmitting("ses_1", "other"))
    assert turn.form == old
    live.apply(FormSubmitting("ses_1", "old"))
    assert turn.form is None
    live.apply(new)
    live.apply(FormResolved(old, None))
    assert turn.form == new
    live.apply(FormResolved(old, "refused"))
    assert turn.form == new
    live.apply(FormResolved(new, None))
    assert turn.form is None


def test_a_late_form_refusal_belongs_to_its_original_submission_and_turn() -> None:
    from thoth.conversations import FormResolved, FormSubmitting
    from thoth.engine import Finished, FormAsked

    live = LiveConversations()
    talk = Conversation()
    turn = talk.asked("first")
    live.keep("ses_1", talk)
    old = FormAsked("ses_1", "old", ())
    new = FormAsked("ses_1", "new", ())
    live.apply(old)
    live.apply(FormSubmitting("ses_1", "old"))
    live.apply(new)
    live.apply(FormSubmitting("ses_1", "new"))
    live.apply(FormResolved(old, "refused"))
    assert turn.form is None
    live.apply(FormResolved(new, "refused"))
    assert turn.form == new

    live.apply(FormSubmitting("ses_1", "new"))
    live.apply(Finished("ses_1"))
    latest = talk.asked("second")
    live.apply(FormResolved(new, "refused"))
    assert latest.form is None


def test_asking_reports_update_live_state_without_a_screen() -> None:
    from thoth.conversations import NotSent, Opened, Queued, Sent, State

    live = LiveConversations()
    talk = Conversation()
    turn = talk.asked("question")
    live.opened(Opened(talk, "ses_1"))
    live.opened(Sent(turn, "message"))
    live.opened(Queued(talk, "next", "follow up"))
    assert live.get("ses_1") is talk
    assert turn.message == "message"
    assert [item.message for item in talk.waiting] == ["next"]
    live.opened(NotSent(turn, "refused"))
    assert turn.state is State.FAILED
    assert turn.error == "refused"


def test_a_kept_conversation_says_what_its_engine_can_do() -> None:
    """So the window hides what the Engine cannot do in it."""
    cannot = Abilities(go_back=False, show_changes=False, take_back=False)
    live = LiveConversations(abilities=lambda: cannot)
    talk = Conversation()
    live.keep("ses_1", talk)
    assert talk.abilities == cannot


def test_a_new_conversation_can_do_everything_until_kept() -> None:
    assert Conversation().abilities == Abilities(
        go_back=True, show_changes=True, take_back=True
    )
