"""Requests from the Agent CLI that wait for the Harness's answer. Used on the
loop thread only."""

from __future__ import annotations

import asyncio


class Waiting[T]:
    def __init__(self) -> None:
        #: Each request's answer to come, and its answer if it is cancelled.
        self._held: dict[tuple[str, str], tuple[asyncio.Future[T], T]] = {}

    def hold(self, session: str, request: str, cancelled: T) -> asyncio.Future[T]:
        answered: asyncio.Future[T] = asyncio.get_running_loop().create_future()
        self._held[session, request] = (answered, cancelled)
        return answered

    def give(self, session: str, request: str, answer: T) -> None:
        held = self._held.get((session, request))
        if held is None or held[0].done():
            raise LookupError(f"no request {request} waits in {session}")
        answered, _ = self._held.pop((session, request))
        answered.set_result(answer)

    def drop(self, session: str, request: str) -> None:
        self._held.pop((session, request), None)

    def cancel(self, session: str) -> None:
        """Answer each of the session's requests as cancelled."""
        for key in [key for key in self._held if key[0] == session]:
            answered, cancelled = self._held.pop(key)
            if answered.done():  # Withdrawn: its hold goes a step later.
                continue
            answered.set_result(cancelled)
