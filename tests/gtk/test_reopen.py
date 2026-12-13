"""A Conversation reopened from history gets back what the log kept: its
tokens and its Program cards."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from osiris.platform import FakeFileSystem

from tests.test_conversations_history import Kept
from thoth.conversations import HistoryDetails, LiveConversations, PastRecords, Unread
from thoth.engine import ModelRef, PastTurn
from thoth.log import LOG_FILE, HarnessLog

GPT = ModelRef("openai", "gpt-5.5")


def test_a_reopened_conversation_offers_its_program_card_again() -> None:
    log = HarnessLog(FakeFileSystem(), Path("/home/tester") / LOG_FILE)
    log.write("sent", session="ses_1", text="build me a timer")
    log.write(
        "changed",
        summary="Made Pomodoro",
        undo={"action": "trash_program", "name": "pomodoro"},
        program="pomodoro",
    )
    details = HistoryDetails(
        LiveConversations(),
        Unread(Kept()),
        PastRecords(log, SimpleNamespace(sent_in=lambda _: {})),
        frozenset,
        lambda _session: None,
    )
    talk = details.restored("ses_1", [PastTurn("build me a timer", "Made it.", GPT)])
    assert talk.turns[0].programs == ["pomodoro"]


def test_recovery_identifies_old_answers_that_the_restarted_engine_lost():
    from thoth.conversations import Conversation, State

    live = LiveConversations()
    for session in ("active", "lost", "unsent"):
        talk = Conversation(session=session)
        turn = talk.asked("question")
        if session != "unsent":
            turn.message = f"{session}_message"
            turn.move(State.ANSWERING)
        live.keep(session, talk)
    details = HistoryDetails(
        live,
        Unread(Kept()),
        PastRecords(
            HarnessLog(FakeFileSystem(), Path("/home/tester") / LOG_FILE),
            SimpleNamespace(sent_in=lambda _: {}),
        ),
        frozenset,
        lambda _: None,
    )
    assert details.restore_running(frozenset({"active"}), restarted=True) == ("lost",)
    assert details.restore_running(frozenset({"active"}), restarted=False) == ()
