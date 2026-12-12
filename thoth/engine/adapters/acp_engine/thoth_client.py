"""Thoth's side of ACP: what the Agent CLI sends, turned into Engine events."""

from __future__ import annotations

import asyncio
import queue
from typing import Any

from acp.schema import RequestPermissionResponse, ToolCallUpdate

from thoth.engine import Event
from thoth.engine.adapters.acp_engine.updates import UpdateReader


class ThothClient:
    def __init__(self, events: queue.Queue[Event | None], reader: UpdateReader) -> None:
        self._events = events
        self._reader = reader

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        if (event := self._reader.read(session_id, update)) is not None:
            self._events.put(event)

    async def request_permission(
        self, session_id: str, tool_call: ToolCallUpdate, **_: Any
    ) -> RequestPermissionResponse:
        """Held until the Harness answers the request."""
        self._events.put(self._reader.requested(session_id, tool_call))
        answered: asyncio.Future[RequestPermissionResponse] = (
            asyncio.get_running_loop().create_future()
        )
        return await answered
