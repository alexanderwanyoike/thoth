"""The launchers in apps/harness load Thoth from the checkout they run from,
and from the machine's copy only when they are installed."""

import importlib.util
from pathlib import Path
from types import ModuleType

LAUNCHERS = Path(__file__).resolve().parents[1] / "apps" / "harness"


def find_thoth() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "find_thoth", LAUNCHERS / "find_thoth.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    # Installed in /usr/share/osiris/harness, the launcher's repository is
    # /usr/share, which holds a thoth folder that is not the package.
    usr_share = tmp_path / "share"
    (usr_share / "thoth").mkdir(parents=True)
    installed = package(tmp_path / "lib", "thoth")

    found = find_thoth().library_folders(usr_share, {"thoth": installed})

    assert found == [installed]
