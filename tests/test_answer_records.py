from pathlib import Path
from types import SimpleNamespace

from thoth.conversations import AnswerRecords, Conversation
from thoth.engine import EngineError, EngineNotFound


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


def test_a_conversation_the_engine_cannot_place_credits_no_project() -> None:
    from osiris.platform import FakeFileSystem

    from thoth.log import HarnessLog

    home = Path("/home/tester")
    log = HarnessLog(FakeFileSystem(), home / "log.jsonl")
    log.write("sent", session="ses_1", text="edit timer")

    def gone(_session: str) -> Path:
        raise EngineNotFound("HTTP 404: no such session")

    folders = SimpleNamespace(folder_of=gone)
    records = AnswerRecords(log, lambda: None, folders, home)

    assert records.credit("ses_1") == []


def test_records_changes_proposals_and_selects_the_first_program_project() -> None:
    from thoth.log import Change
    from thoth.proposals import Proposal

    change = Change("Made Timer", None, "timer")
    proposal = Proposal("review", "Review changes", "Instructions")
    log = SimpleNamespace(
        changes_by_question=lambda _session: [[change]],
        asked_at=lambda _session: None,
        proposals_by_question=lambda _session: [[proposal]],
    )
    moved = []
    folders = SimpleNamespace(
        worked_on=lambda session, folder: moved.append((session, folder))
    )
    home = Path("/home/tester")
    records = AnswerRecords(log, lambda: None, folders, home)
    conversation = Conversation()
    turn = conversation.asked("make timer")

    record = records.capture("ses_1")
    folder = records.apply(record, record.changes, turn)
    assert folder is not None
    records.move("ses_1", folder)

    assert turn.changes == [change]
    assert turn.proposals == [proposal]
    assert moved == [("ses_1", home / "Code" / "timer")]


def test_ending_an_answer_records_it_and_reports_to_screens() -> None:
    from thoth.conversations import AnswerRecorded, AnswerWork, LiveConversations
    from thoth.engine import Finished

    live = LiveConversations()
    conversation = Conversation()
    conversation.asked("make timer")
    live.keep("ses_1", conversation)
    events = []
    records = SimpleNamespace(
        capture=lambda _session: "record",
        credit=lambda session, record: events.append(("credit", session, record)) or [],
        apply=lambda record, changes, turn: (
            events.append(("apply", record, changes, turn))
            or Path("/home/tester/Code/timer")
        ),
        move=lambda session, folder: events.append(("move", session, folder)),
    )
    work = AnswerWork(
        live,
        records,
        lambda job, done: done(job()),
        SimpleNamespace(report=events.append),
    )

    work.ended(Finished("ses_1"))

    assert events == [
        ("credit", "ses_1", "record"),
        ("apply", "record", [], conversation.turns[-1]),
        AnswerRecorded("ses_1"),
        ("move", "ses_1", Path("/home/tester/Code/timer")),
        AnswerRecorded("ses_1"),
    ]


def test_records_are_reported_even_if_the_project_move_fails() -> None:
    from thoth.conversations import AnswerRecorded, AnswerWork, LiveConversations
    from thoth.engine import Finished

    live = LiveConversations()
    conversation = Conversation()
    conversation.asked("make timer")
    live.keep("ses_1", conversation)
    reports = []

    def fail(*_args):
        raise EngineNotFound("HTTP 404: folder gone")

    def run(job, done):
        try:
            result = job()
        except EngineError:
            return
        done(result)

    records = SimpleNamespace(
        capture=lambda _session: None,
        credit=lambda *_: [],
        apply=lambda *_: Path("/home/tester/Code/timer"),
        move=fail,
    )
    work = AnswerWork(live, records, run, SimpleNamespace(report=reports.append))
    work.ended(Finished("ses_1"))

    assert reports == [AnswerRecorded("ses_1")]


def test_ended_answer_keeps_its_records_when_another_question_starts() -> None:
    from osiris.platform import FakeFileSystem

    from thoth.conversations import AnswerWork, LiveConversations
    from thoth.engine import Finished
    from thoth.log import HarnessLog

    home = Path("/home/tester")
    log = HarnessLog(FakeFileSystem(), home / "log.jsonl")
    session = "ses_1"
    log.write("sent", session=session, text="first")
    log.write(
        "changed", session=session, summary="Made Timer", program="timer", undo=None
    )
    live = LiveConversations()
    conversation = Conversation()
    first = conversation.asked("first")
    live.keep(session, conversation)
    history = SimpleNamespace(
        commits_since=lambda *_: [("abc", "Add reset")], label=lambda _: "Timer"
    )
    moved = []
    folders = SimpleNamespace(
        folder_of=lambda _: home,
        worked_on=lambda session, folder: moved.append((session, folder)),
    )
    records = AnswerRecords(log, lambda: history, folders, home)
    pending = []
    work = AnswerWork(
        live,
        records,
        lambda job, done: pending.append((job, done)),
        SimpleNamespace(report=lambda _: None),
    )
    live.apply(Finished(session))
    work.ended(Finished(session))
    following = conversation.asked("second")
    log.write("sent", session=session, text="second")

    while pending:
        job, done = pending.pop(0)
        done(job())

    assert [change.summary for change in first.changes] == [
        "Made Timer",
        "Timer: Add reset",
    ]
    assert following.changes == []
    assert log.changes_by_question(session) == [first.changes, []]
    assert moved == [(session, home / "Code" / "timer")]


def test_an_answer_whose_records_fail_says_so_and_still_reports() -> None:
    """The error went only to stderr: the person saw nothing, and no Screen
    refreshed the Canvas or the sidebar."""
    from thoth.conversations import AnswerRecorded, AnswerWork, LiveConversations
    from thoth.conversations.domain.question_record import QuestionRecord
    from thoth.engine import Finished

    live = LiveConversations()
    conversation = Conversation()
    conversation.asked("make timer")
    live.keep("ses_1", conversation)
    reports = []

    def fails(*_args):
        raise OSError("the log could not be written")

    def run(job, done):
        try:
            result = job()
        except OSError:
            return
        done(result)

    records = SimpleNamespace(
        capture=lambda _session: QuestionRecord(None, None, [], []),
        credit=fails,
        apply=lambda *_: None,
        move=lambda *_: None,
    )
    work = AnswerWork(live, records, run, SimpleNamespace(report=reports.append))
    work.ended(Finished("ses_1"))

    assert reports == [AnswerRecorded("ses_1")]
    assert conversation.turns[-1].note == (
        "Osiris could not record what this answer changed: the log could not be written"
    )


def _ended_with(records, note=""):
    from thoth.conversations import AnswerWork, LiveConversations
    from thoth.engine import Finished

    live = LiveConversations()
    conversation = Conversation()
    conversation.asked("make timer").note = note
    live.keep("ses_1", conversation)
    reports = []

    def run(job, done):
        done(job())

    work = AnswerWork(live, records, run, SimpleNamespace(report=reports.append))
    work.ended(Finished("ses_1"))
    return conversation.turns[-1], reports


def test_an_answer_whose_commits_fail_keeps_what_the_log_already_had() -> None:
    """The Program changes, proposals and the move into its Project were
    known before crediting the shell commits failed."""
    from thoth.conversations.domain.question_record import QuestionRecord

    known = ["a change the tools logged"]
    applied, moved = [], []
    record = QuestionRecord(0, 0.0, known, ["a proposal"])

    def fails(*_args):
        raise OSError("git could not be read")

    records = SimpleNamespace(
        capture=lambda _session: record,
        credit=fails,
        apply=lambda found, changes, turn: (
            applied.append((found, changes)) or Path("/home/tester/Code/timer")
        ),
        move=lambda session, folder: moved.append(folder),
    )
    turn, _reports = _ended_with(records)
    assert applied == [(record, known)]
    assert moved == [Path("/home/tester/Code/timer")]
    assert "git could not be read" in turn.note


def test_an_answer_whose_log_cannot_be_read_says_so_and_keeps_its_note() -> None:
    from thoth.conversations import AnswerRecorded

    def unreadable(_session):
        raise KeyError("summary")

    records = SimpleNamespace(capture=unreadable)
    turn, reports = _ended_with(records, note="The password card expired.")
    assert reports == [AnswerRecorded("ses_1")]
    assert turn.note.startswith("The password card expired.")
    assert "Osiris could not record what this answer changed" in turn.note
