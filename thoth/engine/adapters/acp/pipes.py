"""A child's pipes as the asyncio streams the ACP library reads and writes."""

from __future__ import annotations

import asyncio
from asyncio.streams import FlowControlMixin

from osiris.platform import ChildProcess

#: The library's own default: an answer may carry a large file or picture.
_LIMIT = 50 * 1024 * 1024


async def streams(
    child: ChildProcess,
) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=_LIMIT)
    await loop.connect_read_pipe(
        lambda: asyncio.StreamReaderProtocol(reader), child.stdout
    )
    transport, protocol = await loop.connect_write_pipe(
        lambda: FlowControlMixin(loop=loop), child.stdin
    )
    return reader, asyncio.StreamWriter(transport, protocol, None, loop)
