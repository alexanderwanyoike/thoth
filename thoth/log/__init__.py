"""The log module owns the Thoth log, and the Osiris tools' record read with
it. Its public API today is everything this file defines.

The log keeps everything sent to a model and everything done.

One JSON object per line, appended and never rewritten, so the person can read
it with any tool and nothing in it changes after the fact; the one exception is
deleting a Conversation, which erases it from here too (CONTEXT.md).
"""

from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from osiris.platform import FileSystem
from osiris.records.lines import JsonLines, now

from thoth.proposals import Proposal

#: Relative to the home: the person's data, not configuration.
LOG_FILE = ".local/share/osiris/harness/log.jsonl"


@dataclass(frozen=True)
class Change:
    """Something an action changed, and the step that reverses it, if any."""

    summary: str
    undo: Mapping[str, str] | None
    program: str | None = None
    #: A picture the action made, to show under the answer.
    picture: str | None = None


def change_of(entry: Mapping[str, Any]) -> Change:
    """A logged change; a picture that is not a path's text is left out."""
    picture = entry.get("picture")
    return Change(
        entry["summary"],
        entry["undo"],
        entry.get("program"),
        picture if isinstance(picture, str) else None,
    )


def _made_by(change: Mapping[str, Any], asking: str) -> str:
    """The session a change was made for; one logged before changes named
    their session belongs to the session asked last."""
    session = change.get("session", asking)
    return session if isinstance(session, str) else asking


def _recorded_question(entry: Mapping[str, Any], count: int) -> int:
    index = entry.get("question")
    return index if isinstance(index, int) and 0 <= index < count else -1


def _in_time_order(
    sources: Sequence[list[dict[str, Any]]],
) -> list[tuple[dict[str, Any], int]]:
    """Every entry with the index of the source it came from, merged by time.
    Merged, never sorted, so each source keeps the order it was written in even
    when a clock stepped back, and entries from one instant come in the
    sources' order."""
    tagged = [[(entry, at) for entry in entries] for at, entries in enumerate(sources)]
    return list(heapq.merge(*tagged, key=lambda pair: str(pair[0]["time"])))


class Record(Protocol):
    """Another program's record of what it did for the Harness's sessions,
    in the log's own line shape, such as the Osiris tools'."""

    def entries(self) -> list[dict[str, Any]]: ...

    def keep(self, entries: Iterable[dict[str, Any]]) -> None:
        """Write the record again with only ``entries``."""
        ...


class HarnessLog:
    def __init__(
        self,
        files: FileSystem,
        path: Path,
        clock: Callable[[], datetime] = now,
        records: Sequence[Record] = (),
    ) -> None:
        self._lines = JsonLines(files, path, clock)
        #: Read as part of the log, in time order; written only by their owners.
        self._records = tuple(records)

    def write(self, kind: str, **fields: object) -> None:
        self._lines.write(kind, **fields)

    def programs_worked_on(self) -> list[tuple[str, str]]:
        """Each session that changed a Program, and the first Program it changed."""
        first: dict[str, str] = {}
        for session, program in self._program_changes():
            first.setdefault(session, program)
        return list(first.items())

    def programs_of(self, session: str) -> list[str]:
        """The Programs a session changed, each once, in the order it first did."""
        return list(
            dict.fromkeys(
                program
                for changer, program in self._program_changes()
                if changer == session
            )
        )

    def _program_changes(self) -> Iterator[tuple[str, str]]:
        """Each change to a Program, in order, with the session that made it.
        An entry without a session belongs to the latest session named before
        it."""
        session = ""
        for entry in self._entries():
            session = entry.get("session", session)
            if entry["kind"] == "changed" and entry.get("program"):
                yield session, entry["program"]

    def forget(self, session: str) -> None:
        """Erase everything logged for a deleted Conversation, from the log and
        each record: what its questions show, by the same rule (_made_by), so
        an entry naming no session goes with the question asked last before
        it, in whichever file that is."""
        sources = self._sources()
        kept: list[list[dict[str, Any]]] = [[] for _ in sources]
        asking = ""
        for entry, source in _in_time_order(sources):
            if entry["kind"] == "sent":
                asking = entry.get("session", "")
            if _made_by(entry, asking) != session:
                kept[source].append(entry)
        self._lines.keep(kept[0])
        for record, entries in zip(self._records, kept[1:], strict=True):
            record.keep(entries)

    def tokens_spent(self, session: str) -> int:
        """The tokens a session's answers used, counted as the drawer counts
        them while it answers: input, output and reasoning."""
        return sum(
            entry["tokens"]["input"]
            + entry["tokens"]["output"]
            + entry["tokens"]["reasoning"]
            for entry in self._entries()
            if entry["kind"] == "answered" and entry.get("session") == session
        )

    def _entries(self) -> list[dict[str, Any]]:
        return [entry for entry, _source in _in_time_order(self._sources())]

    def _sources(self) -> list[list[dict[str, Any]]]:
        """The log's own entries first, then each record's."""
        return [self._lines.entries(), *(r.entries() for r in self._records)]

    def asked_at(self, session: str) -> datetime | None:
        """When the session was last asked a question."""
        sent = [
            entry["time"]
            for entry in self._entries()
            if entry["kind"] == "sent" and entry.get("session") == session
        ]
        return datetime.fromisoformat(sent[-1]) if sent else None

    def changes_by_question(self, session: str) -> list[list[Change]]:
        """For each question the session was asked, in order, the changes it
        led to: those naming the session, logged after it."""
        return self._by_question(
            session,
            "changed",
            change_of,
        )

    def proposals_by_question(self, session: str) -> list[list[Proposal]]:
        """For each question the session was asked, in order, the skills
        proposed while answering it."""
        return self._by_question(
            session,
            "proposed-skill",
            lambda e: Proposal(e["name"], e["description"], e["body"]),
        )

    def ran_by_question(self, session: str) -> list[list[str]]:
        """For each question the session was asked, the tools of Osiris's own
        servers that ran while answering it, as the Engine names them."""
        return self._by_question(session, "ran", lambda e: str(e["tool"]))

    def _by_question[T](
        self, session: str, kind: str, made: Callable[[dict[str, Any]], T]
    ) -> list[list[T]]:
        """For each question the session was asked, the entries of ``kind``
        logged while answering it, made into what they record."""
        questions: list[list[T]] = []
        asking = ""
        for entry in self._entries():
            if entry["kind"] == "sent":
                asking = entry.get("session", "")
                if asking == session:
                    questions.append([])
            elif entry["kind"] == "went-back" and entry.get("session") == session:
                del questions[len(questions) - entry.get("questions", 0) :]
            elif (
                entry["kind"] == kind
                and questions
                and _made_by(entry, asking) == session
            ):
                questions[_recorded_question(entry, len(questions))].append(made(entry))
        return questions

    def decided(self) -> dict[str, bool]:
        """Each proposed skill the person kept or declined, by name."""
        return {
            entry["name"]: entry["kept"]
            for entry in self._entries()
            if entry["kind"] == "skill-decided"
        }

    def last_changes(self) -> list[Change]:
        """The changes logged since the last question was sent."""
        changes: list[Change] = []
        for entry in self._entries():
            if entry["kind"] == "sent":
                changes = []
            elif entry["kind"] == "changed":
                changes.append(change_of(entry))
        return changes
