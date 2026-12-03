"""The composition root builds Thoth's own tool server with its log, the
theme store and FAL's pictures, so the picture tools are offered."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from osiris.platform import FakeFileSystem, FakeHttpClient

from thoth.bootstrap import tools as bootstrap_tools
from thoth.bootstrap.tools import build

from .test_picture_theme_tool import nord


def test_the_built_tool_server_offers_the_picture_tools() -> None:
    tools = build(FakeFileSystem(), Path("/home/tester"), FakeHttpClient(), nord())

    offered = asyncio.run(tools.list_tools())

    assert "make_picture_theme" in {tool.name for tool in offered}


def test_main_runs_the_server_with_the_machines_theme_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The theme store comes from the Osiris tools' folder, which only the
    launcher puts on the path."""
    ran: list[object] = []

    class Built:
        def __init__(self, store: object) -> None:
            self.store = store

        def run(self) -> None:
            ran.append(self.store)

    monkeypatch.setitem(
        sys.modules, "theme_store", SimpleNamespace(EngineStore=lambda: "engine store")
    )
    monkeypatch.setattr(
        bootstrap_tools, "build", lambda _files, _home, _http, store: Built(store)
    )

    bootstrap_tools.main()

    assert ran == ["engine store"]
