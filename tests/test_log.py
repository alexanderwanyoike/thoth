"""The Harness log read back: the changes the last question led to, so the
drawer can offer to undo them."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from itertools import count
from pathlib import Path
from typing import Any

import pytest
from osiris.platform import FakeFileSystem
from osiris.records.tools import RECORD_FILE, ToolRecord

from thoth.log import LOG_FILE, Change, HarnessLog

HOME = Path("/home/tester")


def log() -> HarnessLog:
    return HarnessLog(FakeFileSystem(), HOME / LOG_FILE)


def test_with_nothing_logged_there_are_no_changes() -> None:
    assert log().last_changes() == []


def test_the_changes_are_those_logged_since_the_last_question() -> None:
    subject = log()
    subject.write("sent", session="ses_1", text="make it calm")
    subject.write("changed", summary="Made Calm", undo=None)
    subject.write("sent", session="ses_1", text="make it warmer")
    subject.write("allowed", session="ses_1", action="osiris_create_theme")
    subject.write(
        "changed",
        summary="Made Ember",
        undo={"action": "delete_theme", "name": "ember"},
    )
    subject.write(
        "changed",
        summary="Applied Ember",
        undo={"action": "apply_theme", "name": "calm"},
    )
    assert subject.last_changes() == [
        Change("Made Ember", {"action": "delete_theme", "name": "ember"}),
        Change("Applied Ember", {"action": "apply_theme", "name": "calm"}),
    ]


def test_a_change_to_a_program_names_it() -> None:
    subject = log()
    subject.write("sent", session="ses_1", text="add a pause button")
    subject.write(
        "changed",
        summary="Pomodoro: Add a pause button",
        undo={"action": "revert_commit", "name": "pomodoro", "commit": "abc"},
        program="pomodoro",
    )
    (change,) = subject.last_changes()
    assert change.program == "pomodoro"


def test_a_change_to_anything_else_names_no_program() -> None:
    subject = log()
    subject.write("changed", summary="Made Harbour", undo=None)
    (change,) = subject.last_changes()
    assert change.program is None


def test_the_log_says_which_program_each_session_worked_on_first() -> None:
    subject = log()
    subject.write("sent", session="ses_1", text="build a timer")
    subject.write("allowed", session="ses_1", action="osiris_create_program")
    subject.write(
        "changed",
        summary="Made Pomodoro",
        undo={"action": "trash_program", "name": "pomodoro"},
        program="pomodoro",
    )
    subject.write(
        "changed",
        summary="Pomodoro: Add a pause",
        undo={"action": "revert_commit", "name": "pomodoro", "commit": "a"},
        program="pomodoro",
    )
    subject.write("sent", session="ses_2", text="make a theme")
    subject.write("changed", summary="Made Harbour", undo=None)
    subject.write("sent", session="ses_3", text="give pomodoro an icon")
    subject.write(
        "changed",
        summary="Pomodoro: Add an icon",
        undo={"action": "revert_commit", "name": "pomodoro", "commit": "b"},
        program="pomodoro",
    )
    assert subject.programs_worked_on() == [
        ("ses_1", "pomodoro"),
        ("ses_3", "pomodoro"),
    ]


def test_the_log_says_which_programs_a_session_changed() -> None:
    subject = log()
    subject.write("sent", session="ses_1", text="build a timer")
    subject.write("changed", summary="Made Pomodoro", undo=None, program="pomodoro")
    subject.write("sent", session="ses_2", text="build notes")
    subject.write("changed", summary="Made Notes", undo=None, program="notes")
    subject.write("sent", session="ses_1", text="add a pause")
    subject.write("changed", summary="Pomodoro: pause", undo=None, program="pomodoro")
    subject.write("changed", summary="Made Clock", undo=None, program="clock")
    assert subject.programs_of("ses_1") == ["pomodoro", "clock"]


def test_forgetting_a_session_erases_everything_logged_for_it() -> None:
    subject = log()
    subject.write("sent", session="ses_1", text="build a timer")
    subject.write("changed", summary="Made Pomodoro", undo=None, program="pomodoro")
    subject.write("sent", session="ses_2", text="hello")
    subject.forget("ses_1")
    assert subject.programs_of("ses_1") == []
    assert subject.last_changes() == []
    subject.write("changed", summary="Made Notes", undo=None, program="notes")
    assert subject.programs_of("ses_2") == ["notes"]


def test_the_tokens_a_session_spent_are_added_up_from_its_answers() -> None:
    subject = log()
    tokens = {
        "input": 100,
        "output": 20,
        "reasoning": 5,
        "cache_read": 900,
        "cache_write": 0,
    }
    subject.write(
        "answered",
        session="ses_1",
        provider="openai",
        model="gpt",
        tokens=tokens,
        cost=0,
    )
    subject.write(
        "answered",
        session="ses_2",
        provider="openai",
        model="gpt",
        tokens=tokens,
        cost=0,
    )
    subject.write(
        "answered",
        session="ses_1",
        provider="openai",
        model="gpt",
        tokens=tokens,
        cost=0,
    )
    assert subject.tokens_spent("ses_1") == 250
    assert subject.tokens_spent("ses_3") == 0


def test_each_question_of_a_session_gets_back_the_changes_it_led_to() -> None:
    subject = log()
    made = {"action": "trash_program", "name": "pomodoro"}
    commit = {"action": "revert_commit", "name": "pomodoro", "commit": "a"}
    subject.write("sent", session="ses_1", text="build a timer")
    subject.write("changed", summary="Made Pomodoro", undo=made, program="pomodoro")
    subject.write("sent", session="ses_2", text="make a theme")
    subject.write("changed", summary="Made Harbour", undo=None)
    subject.write("sent", session="ses_1", text="thanks")
    subject.write("sent", session="ses_1", text="add a pause")
    subject.write("changed", summary="Pomodoro: pause", undo=commit, program="pomodoro")
    assert subject.changes_by_question("ses_1") == [
        [Change("Made Pomodoro", made, program="pomodoro")],
        [],
        [Change("Pomodoro: pause", commit, program="pomodoro")],
    ]


def test_questions_gone_back_from_lead_to_no_changes_any_more() -> None:
    """Their changes would otherwise be matched to the answers still there."""
    subject = log()
    subject.write("sent", session="ses_1", text="make x.txt")
    subject.write("changed", summary="Made x", undo=None)
    subject.write("sent", session="ses_1", text="make y.txt")
    subject.write("changed", summary="Made y", undo=None)
    subject.write("went-back", session="ses_1", message="msg_2", questions=1)
    subject.write("sent", session="ses_1", text="make z.txt")
    assert subject.changes_by_question("ses_1") == [
        [Change("Made x", None)],
        [],
    ]


def test_a_change_goes_to_the_question_of_the_session_that_made_it() -> None:
    subject = log()
    subject.write("sent", session="ses_A", text="build a timer")
    subject.write("sent", session="ses_B", text="make it calm")
    subject.write(
        "changed",
        session="ses_A",
        summary="Made Pomodoro",
        undo=None,
        program="pomodoro",
    )
    assert subject.changes_by_question("ses_A") == [
        [Change("Made Pomodoro", None, "pomodoro")]
    ]
    assert subject.changes_by_question("ses_B") == [[]]


def test_each_question_gets_back_the_skills_proposed_while_answering_it() -> None:
    from thoth.proposals import Proposal

    subject = log()
    subject.write("sent", session="ses_1", text="tidy my imports")
    subject.write(
        "proposed-skill",
        session="ses_1",
        name="tidy-imports",
        description="Sort imports",
        body="Run ruff.",
    )
    subject.write("sent", session="ses_2", text="elsewhere")
    subject.write(
        "proposed-skill", session="ses_2", name="other", description="", body=""
    )
    subject.write("sent", session="ses_1", text="thanks")
    assert subject.proposals_by_question("ses_1") == [
        [Proposal("tidy-imports", "Sort imports", "Run ruff.")],
        [],
    ]


def test_a_proposal_kept_or_declined_says_so() -> None:
    subject = log()
    subject.write("skill-decided", name="tidy-imports", kept=True)
    subject.write("skill-decided", name="other", kept=False)
    assert subject.decided() == {"tidy-imports": True, "other": False}


def ticking() -> Callable[[], datetime]:
    """A clock a second on each time it is read, shared by log and record."""
    times = (datetime(2026, 11, 29, 12, 0, second, tzinfo=UTC) for second in count())
    return lambda: next(times)


def with_the_record(files: FakeFileSystem) -> tuple[HarnessLog, ToolRecord]:
    clock = ticking()
    tools = ToolRecord(files, HOME / RECORD_FILE, clock=clock)
    return HarnessLog(files, HOME / LOG_FILE, clock=clock, records=(tools,)), tools


def test_what_the_osiris_tools_recorded_goes_to_the_question_that_asked() -> None:
    subject, tools = with_the_record(FakeFileSystem())
    subject.write("sent", session="ses_1", text="make it calm")
    tools.write("ran", session="ses_1", tool="osiris_create_theme")
    tools.write("changed", session="ses_1", summary="Made Calm", undo=None)
    subject.write("sent", session="ses_1", text="and warmer")
    tools.write("changed", session="ses_1", summary="Made Ember", undo=None)
    assert subject.changes_by_question("ses_1") == [
        [Change("Made Calm", None)],
        [Change("Made Ember", None)],
    ]
    assert subject.ran_by_question("ses_1") == [["osiris_create_theme"], []]
    assert subject.last_changes() == [Change("Made Ember", None)]


def test_forgetting_a_session_erases_it_from_the_osiris_tools_record_too() -> None:
    files = FakeFileSystem()
    subject, tools = with_the_record(files)
    subject.write("sent", session="ses_1", text="make it calm")
    tools.write("changed", session="ses_1", summary="Made Calm", undo=None)
    subject.forget("ses_1")
    assert tools.entries() == []


def test_a_record_entry_naming_no_session_goes_with_the_conversation_before_it() -> (
    None
):
    """A call the Engine sent with no session belongs to the session logged
    just before it, in the record as in the log, so deleting that
    Conversation erases it and no other Conversation takes it."""
    files = FakeFileSystem()
    subject, tools = with_the_record(files)
    subject.write("sent", session="ses_0", text="make it calm")
    subject.write("sent", session="ses_1", text="and warmer")
    tools.write("changed", summary="Made Ember", undo=None)
    subject.forget("ses_1")
    assert tools.entries() == []
    assert subject.changes_by_question("ses_0") == [[]]


def test_a_clock_stepped_back_never_reorders_the_logs_own_lines() -> None:
    """A clock can step back, after a suspend or a time correction; the log's
    own lines stay in the order they were written."""
    seconds = iter([0, 10, 5])

    def clock() -> datetime:
        return datetime(2026, 11, 29, 12, 0, next(seconds), tzinfo=UTC)

    files = FakeFileSystem()
    tools = ToolRecord(files, HOME / RECORD_FILE)
    subject = HarnessLog(files, HOME / LOG_FILE, clock=clock, records=(tools,))
    subject.write("sent", session="ses_1", text="make it calm")
    subject.write("sent", session="ses_1", text="and warmer")
    subject.write("changed", session="ses_1", summary="Made Ember", undo=None)
    assert subject.changes_by_question("ses_1") == [[], [Change("Made Ember", None)]]


def test_a_recorded_change_shows_in_no_other_conversation() -> None:
    subject, tools = with_the_record(FakeFileSystem())
    subject.write("sent", session="ses_1", text="make it calm")
    subject.write("sent", session="ses_2", text="build a timer")
    tools.write("changed", session="ses_1", summary="Made Calm", undo=None)
    assert subject.changes_by_question("ses_1") == [[Change("Made Calm", None)]]
    assert subject.changes_by_question("ses_2") == [[]]


def test_changes_logged_before_the_record_existed_still_show() -> None:
    """The Osiris tools wrote into the log itself before they kept a record."""
    subject, tools = with_the_record(FakeFileSystem())
    subject.write("sent", session="ses_1", text="make it calm")
    subject.write("changed", session="ses_1", summary="Made Calm", undo=None)
    subject.write("sent", session="ses_1", text="and warmer")
    tools.write("changed", session="ses_1", summary="Made Ember", undo=None)
    assert subject.changes_by_question("ses_1") == [
        [Change("Made Calm", None)],
        [Change("Made Ember", None)],
    ]


def test_deleting_erases_what_the_conversation_shows_and_nothing_else() -> None:
    """While one Conversation still answers, another is asked; an entry naming
    no session shows under the one asked last, so deleting that one erases it
    and deleting the other leaves it."""
    files = FakeFileSystem()
    subject, tools = with_the_record(files)
    subject.write("sent", session="ses_2", text="build a timer")
    subject.write("sent", session="ses_1", text="make it calm")
    subject.write(
        "answered", session="ses_2", provider="p", model="m", tokens={}, cost=0
    )
    tools.write("changed", summary="Made Calm", undo=None)
    assert subject.changes_by_question("ses_1") == [[Change("Made Calm", None)]]
    subject.forget("ses_2")
    assert subject.changes_by_question("ses_1") == [[Change("Made Calm", None)]]
    subject.forget("ses_1")
    assert tools.entries() == []


def test_a_reopened_conversation_gets_back_the_picture_a_change_made() -> None:
    """Review of #199: written after the code. A restart reads the pictures
    from the log, and a picture that is not a path's text is left out."""
    subject = log()
    made = {"action": "delete_theme", "name": "misty-forest"}
    subject.write("sent", session="ses_1", text="paint me a forest")
    subject.write(
        "changed", summary="Made Misty Forest", undo=made, picture="/p/forest.png"
    )
    subject.write("changed", summary="Odd entry", undo=None, picture=7)
    assert subject.changes_by_question("ses_1") == [
        [
            Change("Made Misty Forest", made, picture="/p/forest.png"),
            Change("Odd entry", None),
        ]
    ]


def test_real_file_reads_only_appended_lines_and_handles_forget(tmp_path: Path) -> None:
    from osiris.platform import RealFileSystem

    log_path = tmp_path / "log.jsonl"
    subject = HarnessLog(RealFileSystem(), log_path)
    subject.write("sent", session="ses_1", text="one")
    subject.write(
        "answered",
        session="ses_1",
        provider="p",
        model="m",
        tokens={"input": 10, "output": 5, "reasoning": 0},
        cost=0,
    )
    assert subject.tokens_spent("ses_1") == 15

    # Appended entry is picked up incrementally.
    subject.write(
        "answered",
        session="ses_1",
        provider="p",
        model="m",
        tokens={"input": 20, "output": 10, "reasoning": 5},
        cost=0,
    )
    assert subject.tokens_spent("ses_1") == 50

    # Forgetting rewrites the file and invalidates the cache.
    subject.forget("ses_1")
    assert subject.tokens_spent("ses_1") == 0
    assert subject.asked_at("ses_1") is None


class _ReadUnderLock(dict[str, Any]):
    """A part of the index that fails if it is read without the log's lock."""

    def __init__(self, data: dict[str, Any], lock: threading.Lock) -> None:
        super().__init__(data)
        self._lock = lock

    def _held(self) -> None:
        assert self._lock.locked(), "the index was read without the log's lock"

    def get(self, *args: Any) -> Any:
        self._held()
        return super().get(*args)

    def items(self) -> Any:
        self._held()
        return super().items()

    def keys(self) -> Any:
        self._held()
        return super().keys()

    def __iter__(self) -> Iterator[str]:
        self._held()
        return super().__iter__()


class _ListReadUnderLock(list[Any]):
    def __init__(self, data: list[Any], lock: threading.Lock) -> None:
        super().__init__(data)
        self._lock = lock

    def __iter__(self) -> Iterator[Any]:
        assert self._lock.locked(), "the index was read without the log's lock"
        return super().__iter__()


@pytest.mark.parametrize(
    "query",
    [
        lambda subject: subject.programs_worked_on(),
        lambda subject: subject.programs_of("ses_1"),
        lambda subject: subject.tokens_spent("ses_1"),
        lambda subject: subject.asked_at("ses_1"),
        lambda subject: subject.changes_by_question("ses_1"),
        lambda subject: subject.proposals_by_question("ses_1"),
        lambda subject: subject.ran_by_question("ses_1"),
        lambda subject: subject.decided(),
        lambda subject: subject.last_changes(),
    ],
)
def test_a_query_reads_the_index_only_while_no_other_thread_can_add_to_it(
    query: Callable[[HarnessLog], object],
) -> None:
    """Another thread's question folds new lines into the same index; a read
    outside the lock can see a dictionary change size mid-read. A thread race
    is not repeatable, so the test checks the lock is held at each read."""
    subject = log()
    subject.write("sent", session="ses_1", text="build a timer")
    subject.write("changed", summary="Made Pomodoro", undo=None, program="pomodoro")
    query(subject)
    index, lock = subject._index, subject._lock
    assert index is not None
    for name, value in vars(index).items():
        if isinstance(value, dict):
            setattr(index, name, _ReadUnderLock(value, lock))
        elif isinstance(value, list):
            setattr(index, name, _ListReadUnderLock(value, lock))
    query(subject)
