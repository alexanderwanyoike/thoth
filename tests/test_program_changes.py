"""Showing what a question changed and going back to before it are use cases
in the programs module, with a fake Program history and a fake Engine."""

from osiris.platform import CommandError

from thoth.engine import EngineError, FileChange, PastTurn, Revert
from thoth.programs import (
    BackOutcome,
    ChangesRead,
    GoBack,
    ShowChanges,
    WentBack,
)

PATCH = (
    "diff --git a/main.py b/main.py\n--- a/main.py\n+++ b/main.py\n"
    "@@ -1 +1 @@\n-old\n+new\n"
)
BEFORE = [PastTurn("Make a timer", "Made it.", None)]


class History:
    def __init__(self, held: set[str], gone: frozenset[str] = frozenset()) -> None:
        self._held = held
        self._gone = gone

    def held(self, name: str, commits: list[str]) -> list[str]:
        if name in self._gone:
            raise CommandError(["git"], 128, "not a git repository")
        return [commit for commit in commits if commit in self._held]

    def patch(self, name: str, commit: str) -> str:
        return PATCH


def test_a_commit_still_held_shows_its_files() -> None:
    read = ShowChanges(History({"abc"})).read((("timer", "abc"),))

    assert [change.path for change in read.files] == ["timer/main.py"]
    assert (read.gone, read.replaced) == ((), False)


def test_a_commit_rewritten_later_cannot_be_shown() -> None:
    read = ShowChanges(History(set())).read((("timer", "abc"),))

    assert read == ChangesRead(files=(), gone=(), replaced=True)


def test_a_program_that_is_gone_cannot_be_shown() -> None:
    history = History(set(), gone=frozenset({"timer"}))

    read = ShowChanges(history).read((("timer", "abc"),))

    assert read == ChangesRead(files=(), gone=("timer",), replaced=False)


class Harness:
    def __init__(self, revert: Revert | EngineError | None) -> None:
        self._revert = revert
        self.resumed: list[str] = []

    def go_back(self, session: str, message: str) -> Revert | None:
        if isinstance(self._revert, EngineError):
            raise self._revert
        return self._revert

    def resume(self, session: str) -> list[PastTurn]:
        self.resumed.append(session)
        return BEFORE


class Log:
    def __init__(self) -> None:
        self.written: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.written.append((kind, fields))


def test_going_back_logs_the_files_put_back_and_the_questions_dropped() -> None:
    """The Thoth log drops those questions' changes when it is read again."""
    change = FileChange("y.txt", "deleted", 0, 1, "-y\n")
    log = Log()

    GoBack(Harness(Revert((change,), restorable=True)), log).go_back(
        "ses_1", "msg_1", 3
    )

    assert log.written == [
        (
            "went-back",
            {
                "session": "ses_1",
                "message": "msg_1",
                "questions": 3,
                "files": ["y.txt"],
            },
        )
    ]


def test_going_back_where_the_files_cannot_be_put_back_is_logged() -> None:
    log = Log()

    GoBack(Harness(Revert((), restorable=False)), log).go_back("ses_1", "msg_1", 1)

    assert log.written == [
        ("could-not-go-back", {"session": "ses_1", "message": "msg_1"})
    ]


def test_going_back_brings_back_the_conversation_before_the_question() -> None:
    harness = Harness(Revert((), restorable=True))

    went = GoBack(harness, Log()).go_back("ses_1", "msg_1", 1)

    assert went == WentBack(BackOutcome.WENT_BACK, past=BEFORE)


def test_a_folder_that_cannot_be_put_back_changes_nothing() -> None:
    harness = Harness(Revert((), restorable=False))

    went = GoBack(harness, Log()).go_back("ses_1", "msg_1", 1)

    assert went == WentBack(BackOutcome.NOT_RESTORABLE)
    assert harness.resumed == []


def test_an_answer_still_running_cannot_be_gone_back_from() -> None:
    went = GoBack(Harness(None), Log()).go_back("ses_1", "msg_1", 1)

    assert went == WentBack(BackOutcome.STILL_ANSWERING)


def test_an_engine_error_is_told() -> None:
    went = GoBack(Harness(EngineError("HTTP 500: no")), Log()).go_back(
        "ses_1", "msg_1", 1
    )

    assert went == WentBack(BackOutcome.FAILED, error=str(EngineError("HTTP 500: no")))
