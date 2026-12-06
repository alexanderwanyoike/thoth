from pathlib import Path
from types import SimpleNamespace

from thoth.conversations import AnswerRecords, Conversation


def test_the_commands_a_question_ran_are_recorded_without_a_screen() -> None:
    log = SimpleNamespace(ran_by_question=lambda _session: [["osiris_list_programs"]])
    conversation = Conversation()
    conversation.asked("list programs")
    records = AnswerRecords(log, lambda: None, None, Path("/home/tester"))

    records.ran("ses_1", conversation)

    assert conversation.turns[-1].served == 1


def test_credits_commits_in_the_conversations_project() -> None:
    from osiris.platform import FakeFileSystem

    from thoth.log import HarnessLog

    home = Path("/home/tester")
    log = HarnessLog(FakeFileSystem(), home / "log.jsonl")
    log.write("sent", session="ses_1", text="edit timer")
    history = SimpleNamespace(
        commits_since=lambda _project, _asked: [("abc", "Add reset")],
        label=lambda _project: "Timer",
    )
    folders = SimpleNamespace(folder_of=lambda _session: home / "Code" / "timer")
    records = AnswerRecords(log, lambda: history, folders, home)

    records.credit("ses_1")

    assert [change.summary for change in log.changes_by_question("ses_1")[-1]] == [
        "Timer: Add reset"
    ]
