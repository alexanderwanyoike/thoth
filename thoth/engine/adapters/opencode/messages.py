"""What opencode's messages hold, read into what the Engine port gives."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from thoth.engine import (
    FileChange,
    PastTurn,
    Question,
)
from thoth.engine.adapters.opencode.model_reference import model_ref
from thoth.markdown import next_step
from thoth.picker import Entry


def context_parts(message: dict[str, Any]) -> list[tuple[str, str]]:
    """A context message's parts, each with the kind it counts as."""
    if message["type"] == "system":
        return [("instructions", message.get("text", ""))]
    if message["type"] == "user":
        return [("questions", message.get("text", ""))]
    if message["type"] != "assistant":
        return []
    return [
        ("tools", json.dumps(part))
        if part["type"] == "tool"
        else ("answers", part.get("text", ""))
        for part in message.get("content", [])
    ]


def tokens_in_use(tokens: dict[str, Any]) -> int:
    """The tokens an answer's context held: its input, what it read from and
    wrote to the cache, and its output."""
    cache = tokens.get("cache", {})
    return int(
        tokens["input"]
        + cache.get("read", 0)
        + cache.get("write", 0)
        + tokens["output"]
    )


def step_time(message: dict[str, Any], before: float | None) -> float | None:
    """When this step ended or, if it never finished, began."""
    times = message.get("time") or {}
    ended = times.get("completed", times.get("created"))
    return ended / 1000 if ended is not None else before


def _uri(entry: Entry) -> str:
    """A Project's file by its path; a server's resource by its own URI."""
    return Path(entry.key).as_uri() if entry.kind == "file" else entry.key


def attachments(question: Question) -> dict[str, list[dict[str, Any]]]:
    """Picked files, resources and skills, each with where the text mentions
    it; a picked server is only named in the text."""
    text = question.text
    found: dict[str, list[dict[str, Any]]] = {}
    for ref in question.references:
        mention = {
            "start": ref.start,
            "end": ref.end,
            "text": text[ref.start : ref.end],
        }
        if ref.entry.kind in ("file", "resource"):
            found.setdefault("files", []).append(
                {
                    "uri": _uri(ref.entry),
                    "name": ref.entry.label,
                    "mention": mention,
                }
            )
        elif ref.entry.kind == "skill":
            found.setdefault("skills", []).append(
                {"id": ref.entry.key, "mention": mention}
            )
    for attachment in question.attachments:
        found.setdefault("files", []).append(
            {"uri": attachment.path.as_uri(), "name": attachment.name}
        )
    return found


#: How a note starts in a message's text; a past question ends before it.
_NOTE = "\n\n[Osiris: "


def message_text(question: Question) -> str:
    """The person's words, then each of Thoth's notes."""
    return question.text + "".join(f"{_NOTE}{note}]" for note in question.notes)


def persons_words(text: str) -> str:
    """A message's text without the notes Thoth put after it."""
    return text.split(_NOTE, 1)[0]


def file_changes(files: list[dict[str, Any]]) -> tuple[FileChange, ...]:
    return tuple(
        FileChange(f["file"], f["status"], f["additions"], f["deletions"], f["patch"])
        for f in files
    )


def past_turns(messages: list[dict[str, Any]]) -> list[PastTurn]:
    """A session's questions and answers, from its messages oldest first."""
    turns: list[PastTurn] = []
    for message in messages:
        if message.get("type") == "user":
            turns.append(
                PastTurn(
                    persons_words(message.get("text", "")),
                    "",
                    None,
                    message.get("id", ""),
                    step_time(message, None),
                )
            )
        elif message.get("type") == "assistant" and turns:
            last = replace(turns[-1], finished=step_time(message, turns[-1].finished))
            turns[-1] = last
            said = "".join(
                part.get("text", "")
                for part in message.get("content", [])
                if part.get("type") == "text"
            )
            if said:
                model = message.get("model") or {}
                turns[-1] = replace(
                    last,
                    answer=next_step(last.answer) + said,
                    model=model_ref(model) if model else None,
                )
    return turns
