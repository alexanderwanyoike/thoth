"""The launchers in apps/harness load Thoth from the checkout they run from,
and from the machine's copy only when they are installed."""

from pathlib import Path
from types import ModuleType

from .scripts import load


def find_thoth() -> ModuleType:
    return load("apps/harness/find_thoth.py", "find_thoth")


def package(folder: Path, name: str) -> Path:
    (folder / name).mkdir(parents=True)
    (folder / name / "__init__.py").touch()
    return folder


def test_a_checkout_runs_its_own_code_on_a_machine_with_thoth_installed(
    tmp_path: Path,
) -> None:
    checkout = package(tmp_path / "checkout", "thoth")
    installed = package(tmp_path / "lib", "thoth")

    found = find_thoth().library_folders(checkout, {"thoth": installed})

    assert found == [checkout]


def test_an_installed_launcher_uses_the_machines_library(tmp_path: Path) -> None:
    usr_share = tmp_path / "share"
    (usr_share / "thoth").mkdir(parents=True)
    installed = package(tmp_path / "lib", "thoth")

    found = find_thoth().library_folders(usr_share, {"thoth": installed})

    assert found == [installed]
