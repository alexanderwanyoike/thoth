"""A child's pipes as the asyncio streams the ACP library reads and writes."""

from __future__ import annotations

import asyncio
from asyncio.streams import FlowControlMixin
from dataclasses import dataclass

from osiris.platform import ChildProcess

#: The library's own default: an answer may carry a large file or picture.
_LIMIT = 50 * 1024 * 1024


class _Reading(asyncio.StreamReaderProtocol):
    """Says when the child's output closes: it has ended, or is ending."""

    def __init__(self, reader: asyncio.StreamReader, ended: asyncio.Event) -> None:
        super().__init__(reader)
        self._ended = ended

    def connection_lost(self, exc: Exception | None) -> None:
        super().connection_lost(exc)
        self._ended.set()


@dataclass(frozen=True)
class Streams:
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    #: The output's own transport, for closing it on the loop.
    reading: asyncio.ReadTransport
    #: Set once the output closes.
    ended: asyncio.Event


async def streams(child: ChildProcess) -> Streams:
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=_LIMIT)
    ended = asyncio.Event()
    reading, _ = await loop.connect_read_pipe(
        lambda: _Reading(reader, ended), child.stdout
    )
    transport, protocol = await loop.connect_write_pipe(
        lambda: FlowControlMixin(loop=loop), child.stdin
    )
    writer = asyncio.StreamWriter(transport, protocol, None, loop)
    return Streams(reader, writer, reading, ended)
