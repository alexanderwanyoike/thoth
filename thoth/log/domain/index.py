"""Single-pass query index for the Thoth log."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from thoth.proposals import Proposal


def made_by(change: Mapping[str, Any], asking: str) -> str:
    """The session a change was made for; one logged before changes named
    their session belongs to the session asked last."""
    session = change.get("session", asking)
    return session if isinstance(session, str) else asking


def _recorded_question(entry: Mapping[str, Any], count: int) -> int:
    index = entry.get("question")
    return index if isinstance(index, int) and 0 <= index < count else -1


def _append_bucket[T](
    buckets: dict[str, list[list[T]]],
    session: str,
    entry: Mapping[str, Any],
    value: T,
) -> None:
    questions = buckets.get(session)
    if questions:
        questions[_recorded_question(entry, len(questions))].append(value)


@dataclass
class LogIndex[ChangeT]:
    """Precomputed views of the merged log, built in one pass."""

    first_program: dict[str, str] = field(default_factory=dict)
    programs_of: dict[str, list[str]] = field(default_factory=dict)
    tokens: dict[str, int] = field(default_factory=dict)
    asked_at: dict[str, str] = field(default_factory=dict)
    changes: dict[str, list[list[ChangeT]]] = field(default_factory=dict)
    proposals: dict[str, list[list[Proposal]]] = field(default_factory=dict)
    ran: dict[str, list[list[str]]] = field(default_factory=dict)
    decided: dict[str, bool] = field(default_factory=dict)
    last_changes: list[ChangeT] = field(default_factory=list)
    asking: str = ""
    program_session: str = ""


def fold_entries[ChangeT](
    index: LogIndex[ChangeT],
    entries: Iterable[dict[str, Any]],
    make_change: Callable[[Mapping[str, Any]], ChangeT],
) -> LogIndex[ChangeT]:
    """Fold additional ordered entries into an existing LogIndex."""
    asking = index.asking
    program_session = index.program_session
    for entry in entries:
        kind = entry["kind"]
        program_session = entry.get("session", program_session)
        if kind == "sent":
            asking = entry.get("session", "")
            _on_sent(index, asking, str(entry["time"]))
        elif kind == "went-back":
            _on_went_back(index, entry)
        elif kind == "changed":
            _on_changed(index, entry, asking, program_session, make_change)
        elif kind == "answered":
            _on_answered(index, entry)
        elif kind == "proposed-skill":
            _on_proposed(index, entry, asking)
        elif kind == "ran":
            _on_ran(index, entry, asking)
        elif kind == "skill-decided":
            index.decided[entry["name"]] = entry["kept"]
    index.asking = asking
    index.program_session = program_session
    return index


def build_index[ChangeT](
    entries: Iterable[dict[str, Any]],
    make_change: Callable[[Mapping[str, Any]], ChangeT],
) -> LogIndex[ChangeT]:
    """Fold every merged log entry into queryable per-session indexes."""
    return fold_entries(LogIndex(), entries, make_change)


def _on_sent[ChangeT](index: LogIndex[ChangeT], session: str, when: str) -> None:
    index.last_changes = []
    if not session:
        return
    index.asked_at[session] = when
    index.changes.setdefault(session, []).append([])
    index.proposals.setdefault(session, []).append([])
    index.ran.setdefault(session, []).append([])


def _on_went_back[ChangeT](index: LogIndex[ChangeT], entry: Mapping[str, Any]) -> None:
    session = entry.get("session")
    count = entry.get("questions", 0)
    if not isinstance(session, str) or not isinstance(count, int) or count <= 0:
        return
    for bucket in (index.changes, index.proposals, index.ran):
        questions = bucket.get(session)
        if questions is not None:
            del questions[len(questions) - count :]


def _on_changed[ChangeT](
    index: LogIndex[ChangeT],
    entry: Mapping[str, Any],
    asking: str,
    program_session: str,
    make_change: Callable[[Mapping[str, Any]], ChangeT],
) -> None:
    if "summary" in entry and "undo" in entry:
        change = make_change(entry)
        index.last_changes.append(change)
        owner = made_by(entry, asking)
        _append_bucket(index.changes, owner, entry, change)
    program = entry.get("program")
    if program:
        index.first_program.setdefault(program_session, program)
        seen = index.programs_of.setdefault(program_session, [])
        if program not in seen:
            seen.append(program)


def _on_answered[ChangeT](index: LogIndex[ChangeT], entry: Mapping[str, Any]) -> None:
    session = entry.get("session")
    tokens = entry.get("tokens")
    if isinstance(session, str) and isinstance(tokens, Mapping):
        spent = (
            int(tokens.get("input", 0))
            + int(tokens.get("output", 0))
            + int(tokens.get("reasoning", 0))
        )
        index.tokens[session] = index.tokens.get(session, 0) + spent


def _on_proposed[ChangeT](
    index: LogIndex[ChangeT], entry: Mapping[str, Any], asking: str
) -> None:
    owner = made_by(entry, asking)
    proposal = Proposal(entry["name"], entry["description"], entry["body"])
    _append_bucket(index.proposals, owner, entry, proposal)


def _on_ran[ChangeT](
    index: LogIndex[ChangeT], entry: Mapping[str, Any], asking: str
) -> None:
    owner = made_by(entry, asking)
    _append_bucket(index.ran, owner, entry, str(entry["tool"]))
