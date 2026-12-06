from pathlib import Path

from thoth.conversations import Conversation, RecoverConversations
from thoth.engine import Past, PastTurn
from thoth.loop_call import direct


def test_recovery_reads_only_conversations_not_already_live() -> None:
    home = Path("/home/tester")
    existing = Conversation(session="ses_1")
    live = {"ses_1": existing}
    past = [Past("ses_1", "one", home, 1.0), Past("ses_2", "two", home, 2.0)]
    resumed = []

    def resume(session):
        resumed.append(session)
        return [PastTurn("question", "answer", None)]

    def keep(session, turns):
        restored = Conversation.restored(turns)
        restored.session = session
        live[session] = restored
        return restored

    recovery = RecoverConversations(lambda: past, resume, live.get, keep, direct)
    recovery.restore()

    assert resumed == ["ses_2"]
    assert live["ses_1"] is existing
    assert live["ses_2"].turns[0].answer == "answer"
