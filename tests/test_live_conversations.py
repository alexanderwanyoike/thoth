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
