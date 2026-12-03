"""Setup removes the scripts an older install left in the window's folder,
keeps everything else there, and says what it removed."""

from pathlib import Path
from types import ModuleType

import pytest

from .scripts import load


def harness_setup() -> ModuleType:
    return load("provision/harness.py", "harness_setup")


def test_only_scripts_no_longer_shipped_are_removed_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, target = tmp_path / "apps-harness", tmp_path / "installed"
    source.mkdir()
    target.mkdir()
    (source / "main.py").touch()
    for name in ("main.py", "look.py", "LOGOS-NOTICE"):
        (target / name).touch()
    (target / "skins").mkdir()

    harness_setup().remove_stale_scripts(str(source), str(target))

    assert sorted(path.name for path in target.iterdir()) == [
        "LOGOS-NOTICE",
        "main.py",
        "skins",
    ]
    assert str(target / "look.py") in capsys.readouterr().out
