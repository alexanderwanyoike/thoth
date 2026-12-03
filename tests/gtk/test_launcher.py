"""Trying a Program starts it in its folder through GIO, and a Program that
cannot start is told as LaunchFailed."""

from pathlib import Path

import pytest

from thoth.programs import LaunchFailed
from thoth.ui.launcher import GioLauncher

from .conftest import settle


def test_a_program_starts_in_its_folder(tmp_path: Path) -> None:
    GioLauncher().launch(["touch", "started"], tmp_path)

    assert settle(lambda: (tmp_path / "started").exists())


def test_a_program_that_cannot_start_is_a_launch_failure(tmp_path: Path) -> None:
    with pytest.raises(LaunchFailed):
        GioLauncher().launch([str(tmp_path / "missing")], tmp_path)

