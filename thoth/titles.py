"""What a Conversation is called: its first question, shortened to fit."""

from __future__ import annotations

#: How much of the first question a title keeps.
TITLE_LENGTH = 48
#: The title of a question that is pictures and videos alone.
NO_TEXT = "Pictures and videos"


def title_of(question: str) -> str:
    lines = question.strip().splitlines()
    if not lines:
        return NO_TEXT
    line = lines[0]
    if len(line) <= TITLE_LENGTH:
        return line
    return line[:TITLE_LENGTH].rsplit(" ", 1)[0] + "…"
