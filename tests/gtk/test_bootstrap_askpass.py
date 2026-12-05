"""The composition root gives the askpass helper the machine's processes and
the prompt sudo passes it."""

from __future__ import annotations

import sys

import pytest
from osiris.platform import ProcFs

from thoth.bootstrap import askpass as entry


@pytest.mark.parametrize(
    ("argv", "prompt"),
    [(["askpass", "[sudo] password:"], "[sudo] password:"), (["askpass"], "")],
)
def test_the_helper_gets_the_machines_processes_and_sudos_prompt(
    monkeypatch: pytest.MonkeyPatch, argv: list[str], prompt: str
) -> None:
    seen: list[tuple[object, str]] = []
    monkeypatch.setattr(
        entry, "answer", lambda processes, given: seen.append((processes, given)) or 1
    )
    monkeypatch.setattr(sys, "argv", argv)

    assert entry.main() == 1
    assert isinstance(seen[0][0], ProcFs)
    assert seen[0][1] == prompt
