"""Thoth's side of ACP: what the Agent CLI sends, turned into Engine events."""

from __future__ import annotations

import queue
from typing import Any

from acp.schema import PermissionOption, RequestPermissionResponse, ToolCallUpdate

from thoth.engine import Event
from thoth.engine.adapters.acp_engine.updates import UpdateReader
from thoth.engine.adapters.acp_engine.waiting import Waiting


class ThothClient:
    """Also holds the permission requests that wait for the Harness."""

    def __init__(self, events: queue.Queue[Event | None], reader: UpdateReader) -> None:
        self._events = events
        self._reader = reader
        self._waiting = Waiting()

    async def answer(self, session: str, request: str, kind: str) -> None:
        await self._waiting.answer(session, request, kind)

    async def cancel(self, session: str) -> None:
        await self._waiting.cancel(session)

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        if (event := self._reader.read(session_id, update)) is not None:
            self._events.put(event)

    async def request_permission(
        self,
        session_id: str,
        tool_call: ToolCallUpdate,
        options: list[PermissionOption],
        **_: Any,
    ) -> RequestPermissionResponse:
        """Held until the Harness answers the request."""
        if tool_call.kind == "switch_mode":
            # Always here switches the agent's mode instead of saving a rule;
            # Thoth's Auto mode stays Thoth's.
            options = [option for option in options if option.kind != "allow_always"]
        requested = self._reader.requested(session_id, tool_call, options)
        answered = self._waiting.hold(session_id, requested.request, options)
        self._events.put(requested)
        try:
            return await answered
        finally:
            # Answered, or withdrawn by the agent: either way it waits no more.
            self._waiting.drop(session_id, requested.request)
