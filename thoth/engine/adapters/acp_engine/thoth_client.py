"""Thoth's side of ACP: what the Agent CLI sends, turned into Engine events."""

from __future__ import annotations

import queue
from typing import Any

from thoth.engine import Event
from thoth.engine.adapters.acp_engine.updates import UpdateReader


class ThothClient:
    def __init__(self, events: queue.Queue[Event | None], reader: UpdateReader) -> None:
        self._events = events
        self._reader = reader

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        if (event := self._reader.read(session_id, update)) is not None:
            self._events.put(event)
