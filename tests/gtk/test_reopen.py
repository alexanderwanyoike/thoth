"""A Conversation reopened from history gets back what the log kept: its
tokens and its Program cards."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem

from tests.test_conversations_history import Kept
from thoth.conversations import HistoryDetails, LiveConversations, Unread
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
        LiveConversations(), Unread(Kept()), log, frozenset, lambda _session: None
    )
    talk = details.restored("ses_1", [PastTurn("build me a timer", "Made it.", GPT)])
    assert talk.turns[0].programs == ["pomodoro"]
