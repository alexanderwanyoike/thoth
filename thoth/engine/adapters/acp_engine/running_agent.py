"""The Agent CLI as it runs: its process, and ACP over its pipes."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass

from acp.client.connection import ClientSideConnection
from osiris.platform import ChildProcess

#: How long a closed agent has to end its output before it is stopped.
_END_SECONDS = 5


@dataclass(frozen=True)
class RunningAgent:
    child: ChildProcess
    connection: ClientSideConnection
    writer: asyncio.StreamWriter
    #: Set once the agent's output closes.
    ended: asyncio.Event

    async def end(self) -> None:
        """In the order the child process port asks for: close its input,
        wait for its output to close, then stop it off the loop. The
        library's own close leaves the pipes open."""
        try:
            await self.connection.close()
            self.writer.close()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.ended.wait(), _END_SECONDS)
        finally:
            await asyncio.to_thread(self.child.stop)
