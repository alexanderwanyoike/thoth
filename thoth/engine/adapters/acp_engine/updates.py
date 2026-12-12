"""An Agent CLI's session updates, read into the Engine's events."""

from __future__ import annotations

from collections.abc import Mapping

from acp.schema import (
    AgentMessageChunk,
    ContentToolCallContent,
    PermissionOption,
    TextContentBlock,
    ToolCallProgress,
    ToolCallStart,
    ToolCallUpdate,
    UsageUpdate,
)

from thoth.context import ContextUse
from thoth.engine import (
    Action,
    Event,
    Text,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.engine.adapters.acp_engine.permission_choice import taken


class UpdateReader:
    def __init__(self, names: Mapping[str, Action]) -> None:
        self._names = names
        #: Each call's action and what it works on, from when it started: a
        #: permission request may name only the call.
        self._calls: dict[str, tuple[str, str, bool]] = {}
        #: What fills each session's context window, as the agent last said.
        self._contexts: dict[str, ContextUse] = {}

    def context_use(self, session: str) -> ContextUse:
        return self._contexts.get(session, ContextUse({}, 0))

    def read(self, session: str, update: object) -> Event | None:
        match update:
            case AgentMessageChunk(content=TextContentBlock(text=text)):
                return Text(session, text)
            case ToolCallStart():
                return self._called(session, update)
            case ToolCallProgress(status="completed"):
                return ToolFinished(session, update.tool_call_id, _text(update))
            case UsageUpdate(used=used, size=size):
                # The agent says only how much is used, not by what.
                self._contexts[session] = ContextUse({}, used, size)
            case ToolCallProgress(status="failed"):
                return ToolFinished(
                    session, update.tool_call_id, "", error=_text(update) or "failed"
                )
        return None

    def requested(
        self, session: str, call: ToolCallUpdate, options: list[PermissionOption]
    ) -> ToolRequested:
        own = call.title or ""
        action, started, named = self._calls.get(call.tool_call_id, (own, own, False))
        title = own or started
        return ToolRequested(
            session,
            call.tool_call_id,
            action,
            (title,),
            call.tool_call_id,
            always="allow_always" in taken(options),
            named=named,
        )

    def _called(self, session: str, start: ToolCallStart) -> ToolCalled:
        given = start.raw_input if isinstance(start.raw_input, dict) else {}
        name = start.name or start.title
        action = self._names.get(name, name)
        self._calls[start.tool_call_id] = (action, start.title, name in self._names)
        return ToolCalled(session, start.tool_call_id, given, True, action)


def _text(update: ToolCallProgress) -> str:
    """The text a tool gave back; anything else it gave is left out."""
    return "".join(
        part.content.text
        for part in update.content or ()
        if isinstance(part, ContentToolCallContent)
        and isinstance(part.content, TextContentBlock)
    )
