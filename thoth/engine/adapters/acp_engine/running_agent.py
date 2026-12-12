"""The Agent CLI as it runs: its process, and ACP over its pipes."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass

from acp.client.connection import ClientSideConnection
from osiris.platform import ChildProcess

from thoth.engine.adapters.acp_engine.pipes import Streams
from thoth.engine.adapters.acp_engine.thoth_client import ThothClient

#: How long a closed agent has to end its output before it is stopped.
_END_SECONDS = 5


@dataclass(frozen=True)
class RunningAgent:
    child: ChildProcess
    connection: ClientSideConnection
    #: Thoth's side of the connection.
    client: ThothClient
    pipes: Streams

    @property
    def ended(self) -> asyncio.Event:
        return self.pipes.ended

    async def end(self) -> None:
        """In the order the child process port asks for: close its input,
        wait for its output to close, then stop it off the loop. The
        library's own close leaves the pipes open. An output that outlives
        the agent, held by a program of its own, and an input it no longer
        reads, are closed here on the loop: closed from another thread, their
        transports would never see the end."""
        try:
            await self.connection.close()
            self.pipes.writer.close()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.ended.wait(), _END_SECONDS)
            self.pipes.reading.close()
            # Abort on a transport already closed fails, so only one that
            # still holds what the agent did not read.
            if self.pipes.writer.transport.get_write_buffer_size():
                self.pipes.writer.transport.abort()
        finally:
            await asyncio.to_thread(self.child.stop)
