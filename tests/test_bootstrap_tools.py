"""The composition root builds Thoth's own tool server with its log, the
theme store and FAL's pictures, so the picture tools are offered."""

import asyncio
from pathlib import Path

from osiris.platform import FakeFileSystem, FakeHttpClient

from thoth.bootstrap.tools import build

from .test_picture_theme_tool import nord


def test_the_built_tool_server_offers_the_picture_tools() -> None:
    tools = build(FakeFileSystem(), Path("/home/tester"), FakeHttpClient(), nord())

    offered = asyncio.run(tools.list_tools())

    assert "make_picture_theme" in {tool.name for tool in offered}
