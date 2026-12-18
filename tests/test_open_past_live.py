"""Tests that opening a live Conversation skips Engine resume."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from osiris.platform import FakeFileSystem

from tests.test_conversations_history import Kept
from thoth.conversations import (
    Conversation,
    HistoryDetails,
    HistoryJobs,
    LiveConversations,
    OpenPast,
    PastRecords,
    Unread,
)
from thoth.engine import PastTurn
from thoth.log import LOG_FILE, HarnessLog
from thoth.way_in.in_process import InProcessClient
from thoth.way_in.in_process_parts import InProcessParts


def test_open_past_skips_engine_resume_when_conversation_is_already_live() -> None:
    resumes: list[str] = []

    class Pasts:
        def resume(self, session: str) -> list[PastTurn]:
            resumes.append(session)
            return [PastTurn("hello", "hi", None)]

    live = LiveConversations()
    talk = Conversation(session="ses_1")
    talk.asked("hello")
    live.keep("ses_1", talk)

    unread_store = Kept("ses_1")
    unread = Unread(unread_store)
    log = HarnessLog(FakeFileSystem(), Path("/home/tester") / LOG_FILE)
    details = HistoryDetails(
        live,
        unread,
        PastRecords(log, SimpleNamespace(sent_in=lambda _s: {})),
        frozenset,
        lambda _s: None,
    )
    jobs = HistoryJobs(
        load=SimpleNamespace(),
        open=OpenPast(Pasts(), unread),
        archive=SimpleNamespace(),
        delete=SimpleNamespace(),
        projects=SimpleNamespace(),
        details=details,
    )
    parts = InProcessParts(
        asking=SimpleNamespace(),
        history=jobs,
        back=SimpleNamespace(),
        changes=SimpleNamespace(),
        asking_reports=SimpleNamespace(),
        cards=SimpleNamespace(),
        programs=SimpleNamespace(),
        accounts=SimpleNamespace(),
        skills=SimpleNamespace(),
        connectors=SimpleNamespace(),
        rules=SimpleNamespace(),
        auto_mode=SimpleNamespace(),
        attachments=SimpleNamespace(),
        embeds=SimpleNamespace(),
        workspace=SimpleNamespace(),
        engine=SimpleNamespace(),
        screen=SimpleNamespace(),
    )
    client = InProcessClient(parts)

    opened = client.open_past("ses_1")

    assert opened is talk
    assert resumes == []
    assert unread_store.kept == frozenset()
