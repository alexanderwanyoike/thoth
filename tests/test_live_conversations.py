from thoth.conversations import Conversation, LiveConversations
from thoth.engine import Text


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


def test_a_sent_question_points_at_where_its_pictures_are_kept() -> None:
    from pathlib import Path

    from thoth.conversations import Sent
    from thoth.engine import Attachment

    unsent = Attachment("a1", "image/png", "shot.png", Path("/unsent/a1"), 4)
    kept = Attachment("a1", "image/png", "shot.png", Path("/sessions/ses_1/a1"), 4)
    talk = Conversation()
    turn = talk.asked("what is this?", (unsent,))

    LiveConversations().opened(Sent(turn, "msg_1", (kept,)))

    assert turn.attachments == (kept,)


def test_a_model_chosen_for_a_session_is_in_play_on_its_live_conversation() -> None:
    """Review of PR 197: the snapshots a Screen takes come from here, and
    named the model that last answered over the one just chosen."""
    from thoth.engine import ModelRef

    live = LiveConversations()
    talk = Conversation()
    live.keep("ses_1", talk)
    model = ModelRef("openai", "gpt-6.2-sol", "low")

    live.chose("ses_1", model)
    live.chose("ses_gone", model)

    assert talk.model_in_play(None) == model
