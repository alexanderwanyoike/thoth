"""The log module owns the Thoth log, and the Osiris tools' record read with
it. Its public API today is everything this file defines.

The log keeps everything sent to a model and everything done.

One JSON object per line, appended and never rewritten, so the person can read
it with any tool and nothing in it changes after the fact; the one exception is
deleting a Conversation, which erases it from here too (CONTEXT.md).
"""

from __future__ import annotations

import heapq
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from osiris.platform import FileSystem
from osiris.records.lines import JsonLines, now

from thoth.log.application import CachedLines
from thoth.log.domain import LogIndex, build_index, fold_entries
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
        self._cached = CachedLines(files, path)
        #: Read as part of the log, in time order; written only by their owners.
        self._records = tuple(records)
        self._lock = threading.Lock()
        self._index_version = -1
        self._index_epoch = -1
        self._index_count = 0
        self._index_records: list[list[dict[str, Any]]] | None = None
        self._index: LogIndex[Change] | None = None

    def write(self, kind: str, **fields: object) -> None:
        with self._lock:
            self._lines.write(kind, **fields)

    def _read[T](self, view: Callable[[LogIndex[Change]], T]) -> T:
        """What ``view`` takes from the index, read while no other thread can
        fold new lines into it."""
        with self._lock:
            return view(self._current_index())

    def _current_index(self) -> LogIndex[Change]:
        log_entries, version, epoch = self._cached.read()
        record_entries = [record.entries() for record in self._records]
        if (
            self._index is not None
            and version == self._index_version
            and record_entries == self._index_records
        ):
            return self._index
        if (
            self._index is not None
            and epoch == self._index_epoch
            and record_entries == self._index_records
            and len(log_entries) >= self._index_count
            and self._can_fold_tail(log_entries, record_entries)
        ):
            fold_entries(self._index, log_entries[self._index_count :], change_of)
            self._index_version = version
            self._index_count = len(log_entries)
            return self._index
        merged = (
            log_entries
            if not any(record_entries)
            else [
                entry
                for entry, _source in _in_time_order([log_entries, *record_entries])
            ]
        )
        self._index = build_index(merged, change_of)
        self._index_version = version
        self._index_epoch = epoch
        self._index_count = len(log_entries)
        self._index_records = record_entries
        return self._index

    def _can_fold_tail(
        self,
        log_entries: list[dict[str, Any]],
        record_entries: list[list[dict[str, Any]]],
    ) -> bool:
        if not any(record_entries) or len(log_entries) == self._index_count:
            return True
        max_record = max(
            (str(rec[-1]["time"]) for rec in record_entries if rec), default=""
        )
        return str(log_entries[self._index_count]["time"]) >= max_record

    def programs_worked_on(self) -> list[tuple[str, str]]:
        """Each session that changed a Program, and the first Program it changed."""
        return self._read(lambda index: list(index.first_program.items()))

    def programs_of(self, session: str) -> list[str]:
        """The Programs a session changed, each once, in the order it first did."""
        return self._read(lambda index: list(index.programs_of.get(session, ())))

    def forget(self, session: str) -> None:
        """Erase everything logged for a deleted Conversation, from the log and
        each record: what its questions show, by the same rule (_made_by), so
        an entry naming no session goes with the question asked last before
        it, in whichever file that is."""
        with self._lock:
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
            self._cached.reset()
            self._index = None
            self._index_records = None

    def tokens_spent(self, session: str) -> int:
        """The tokens a session's answers used, counted as the drawer counts
        them while it answers: input, output and reasoning."""
        return self._read(lambda index: index.tokens.get(session, 0))

    def _sources(self) -> list[list[dict[str, Any]]]:
        """The log's own entries first, then each record's."""
        return [self._lines.entries(), *(r.entries() for r in self._records)]

    def asked_at(self, session: str) -> datetime | None:
        """When the session was last asked a question."""
        when = self._read(lambda index: index.asked_at.get(session))
        return datetime.fromisoformat(when) if when is not None else None

    def changes_by_question(self, session: str) -> list[list[Change]]:
        """For each question the session was asked, in order, the changes it
        led to: those naming the session, logged after it."""
        return self._read(
            lambda index: [list(items) for items in index.changes.get(session, ())]
        )

    def proposals_by_question(self, session: str) -> list[list[Proposal]]:
        """For each question the session was asked, in order, the skills
        proposed while answering it."""
        return self._read(
            lambda index: [list(items) for items in index.proposals.get(session, ())]
        )

    def ran_by_question(self, session: str) -> list[list[str]]:
        """For each question the session was asked, the tools of Osiris's own
        servers that ran while answering it, as the Engine names them."""
        return self._read(
            lambda index: [list(items) for items in index.ran.get(session, ())]
        )

    def decided(self) -> dict[str, bool]:
        """Each proposed skill the person kept or declined, by name."""
        return self._read(lambda index: dict(index.decided))

    def last_changes(self) -> list[Change]:
        """The changes logged since the last question was sent."""
        return self._read(lambda index: list(index.last_changes))
