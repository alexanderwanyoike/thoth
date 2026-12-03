"""Setup removes the scripts an older install left in the window's folder,
keeps everything else there, and says what it removed."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SETUP = Path(__file__).resolve().parents[1] / "provision" / "harness.py"


def setup() -> ModuleType:
    spec = importlib.util.spec_from_file_location("harness_setup", SETUP)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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

    setup().remove_stale_scripts(str(source), str(target))

    assert sorted(path.name for path in target.iterdir()) == [
        "LOGOS-NOTICE",
        "main.py",
        "skins",
    ]
    assert str(target / "look.py") in capsys.readouterr().out
