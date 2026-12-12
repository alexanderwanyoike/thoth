"""An Agent CLI's session updates, read into the Engine's events."""

from __future__ import annotations

from acp.schema import AgentMessageChunk, TextContentBlock

from thoth.engine import Event, Text


def event_of(session: str, update: object) -> Event | None:
    match update:
        case AgentMessageChunk(content=TextContentBlock(text=text)):
            return Text(session, text)
    return None
