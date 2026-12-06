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


def test_recovered_answer_reconciles_its_final_engine_text() -> None:
    from thoth.engine import Finished, Text

    home = Path("/home/tester")
    live = {}
    past = [Past("ses_1", "one", home, 1.0)]
    history = [[PastTurn("question", "AB", None, "message")]]
    recovery = RecoverConversations(
        lambda: past,
        lambda _: history[0],
        live.get,
        lambda session, turns: live.setdefault(session, Conversation.restored(turns)),
        direct,
    )
    recovery.restore()
    talk = live["ses_1"]
    talk.apply(Text("ses_1", "B"))
    history[0] = [PastTurn("question", "ABC", None, "message")]
    recovery.reconcile_ending(Finished("ses_1"))
    talk.apply(Finished("ses_1"))
    assert talk.turns[-1].answer == "ABC"


def test_recovery_does_not_overwrite_a_new_turn_with_old_history() -> None:
    from thoth.engine import Finished

    home = Path("/home/tester")
    live = {}
    prior = [PastTurn("old", "old answer", None, "old_id")]
    recovery = RecoverConversations(
        lambda: [Past("ses_1", "one", home, 1.0)],
        lambda _: prior,
        live.get,
        lambda session, turns: live.setdefault(session, Conversation.restored(turns)),
        direct,
    )
    recovery.restore()
    talk = live["ses_1"]
    turn = talk.asked("new")
    turn.message = "new_id"
    turn.answer = "new answer"
    recovery.reconcile_ending(Finished("ses_1"))
    assert turn.answer == "new answer"


def test_a_session_deleted_during_recovery_is_skipped_but_other_errors_are_not():
    import pytest
    from osiris.platform import HttpError

    def resume(session):
        raise HttpError(404 if session == "gone" else 500, "failed")

    recovery = RecoverConversations(
        list, resume, lambda _: None, lambda *_: None, direct
    )
    recovery.restore_sessions(["gone"])
    with pytest.raises(HttpError, match="HTTP 500"):
        recovery.restore_sessions(["broken"])
