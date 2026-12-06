from thoth.conversations import Conversation
from thoth.way_in.in_process_screen import InProcessScreen


def test_screen_client_reports_presence_and_reads_live_and_unread_conversations() -> (
    None
):
    shown = []
    talk = Conversation(session="ses_1")
    client = InProcessScreen(
        lambda session, visible: shown.append((session, visible)) or True,
        lambda: {"ses_1": talk},
        lambda: frozenset({"ses_1"}),
    )
    assert client.show("ses_1", visible=True)
    assert shown == [("ses_1", True)]
    assert client.live() == {"ses_1": talk}
    assert client.unread() == frozenset({"ses_1"})
