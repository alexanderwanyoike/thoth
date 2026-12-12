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

from thoth.context import CHARACTERS, KINDS, ContextUse
from thoth.engine import (
    Action,
    Event,
    PlanUsed,
    Text,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.engine.adapters.acp_engine.permission_choice import taken


class UpdateReader:
    def __init__(self, names: Mapping[str, Action], plan_limits: str = "") -> None:
        self._names = names
        self._plan_limits = plan_limits
        #: Each call's action and what it works on, from when it started: a
        #: permission request may name only the call.
        self._calls: dict[str, tuple[str, str, bool]] = {}
        #: Each session's tokens in use and window, as the agent last said.
        self._used: dict[str, tuple[int, int]] = {}
        #: Each session's characters of each kind, to estimate their shares:
        #: the agent says only how much is used, not by what.
        self._characters: dict[str, dict[str, int]] = {}

    def context_use(self, session: str) -> ContextUse:
        used, window = self._used.get(session, (0, 0))
        characters = self._characters.get(session, {})
        sizes = {kind: characters.get(kind, 0) // CHARACTERS for kind in KINDS}
        return ContextUse(sizes, used, window)

    def asked(self, session: str, text: str) -> None:
        self._count(session, "questions", text)

    def _count(self, session: str, kind: str, text: str) -> None:
        characters = self._characters.setdefault(session, {})
        characters[kind] = characters.get(kind, 0) + len(text)

    def read(self, session: str, update: object) -> Event | None:
        match update:
            case AgentMessageChunk(content=TextContentBlock(text=text)):
                self._count(session, "answers", text)
                return Text(session, text)
            case ToolCallStart():
                return self._called(session, update)
            case ToolCallProgress(status="completed"):
                self._count(session, "tools", _text(update))
                return ToolFinished(session, update.tool_call_id, _text(update))
            case UsageUpdate(used=used, size=size):
                # Its cost is left out: it is not what a person on a plan pays.
                self._used[session] = (used, size)
                return self._plan_used(session, update)
            case ToolCallProgress(status="failed"):
                return ToolFinished(
                    session, update.tool_call_id, "", error=_text(update) or "failed"
                )
        return None

    def _plan_used(self, session: str, update: UsageUpdate) -> PlanUsed | None:
        limit = (
            (update.field_meta or {}).get(self._plan_limits)
            if self._plan_limits
            else None
        )
        if not isinstance(limit, dict):
            return None
        return PlanUsed(
            session,
            str(limit.get("rateLimitType") or ""),
            float(limit.get("utilization") or 0),
            float(limit.get("resetsAt") or 0),
        )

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
