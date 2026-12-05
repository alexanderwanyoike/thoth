"""Osiris's Programs as Thoth reads them: each a value of Thoth's own, so
only the adapter knows Osiris's types."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from osiris.platform.process import CommandError
from osiris.programs.manifest import GENERIC_ICON, Manifest
from osiris.programs.programs import Program as OsirisProgram, ProgramError

from thoth.programs import Installed, NoSuchProgram, Program
from thoth.programs.adapters.osiris_programs import OsirisPrograms

CODE = Path("/home/tester/Code")
SINCE = datetime(2026, 12, 4, tzinfo=UTC)


def manifest(name: str, icon: str | None = None) -> Manifest:
    return Manifest(
        name=name,
        label=name.title(),
        description=f"A {name}",
        icon=icon,
        build=None,
        run=("python3", "main.py"),
    )


class Osiris:
    """Osiris's Programs, with what a test gives them."""

    def __init__(self, *found: OsirisProgram, fails: Exception | None = None):
        self.found = found
        self.fails = fails

    def programs(self) -> list[OsirisProgram]:
        return list(self.found)

    def _known(self, name: str) -> OsirisProgram:
        if self.fails is not None:
            raise self.fails
        for program in self.found:
            if program.manifest.name == name:
                return program
        raise ProgramError(f"There is no Program called {name}")

    def files(self, name: str) -> list[Path]:
        self._known(name)
        return [Path("main.py")]

    def label(self, name: str) -> str:
        return self._known(name).manifest.label

    def manifest(self, name: str) -> Manifest:
        return self._known(name).manifest

    def commits_since(self, name: str, since: datetime) -> list[tuple[str, str]]:
        self._known(name)
        return [("c1", f"since {since.date()}")]


def test_a_program_is_read_into_thoths_own_value() -> None:
    timer = OsirisProgram(manifest("timer", "icon.svg"), CODE / "timer", "h2", "h1")

    (program,) = OsirisPrograms(Osiris(timer)).programs()

    assert program == Program(
        name="timer",
        label="Timer",
        description="A timer",
        icon_file=CODE / "timer" / "icon.svg",
        icon_name=GENERIC_ICON,
        run=("python3", "main.py"),
        source=CODE / "timer",
        installed=Installed.OUT_OF_DATE,
    )


@pytest.mark.parametrize(
    ("installed", "state"),
    [(None, Installed.NOT_INSTALLED), ("h1", Installed.UP_TO_DATE)],
)
def test_whether_a_program_is_installed_comes_from_osiris(
    installed: str | None, state: Installed
) -> None:
    notes = OsirisProgram(manifest("notes"), CODE / "notes", "h1", installed)

    (program,) = OsirisPrograms(Osiris(notes)).programs()

    assert (program.installed, program.icon_file) == (state, None)


def test_a_programs_files_and_label_are_osiris_own() -> None:
    timer = OsirisProgram(manifest("timer"), CODE / "timer", "h1", None)
    catalog = OsirisPrograms(Osiris(timer))

    assert (catalog.files("timer"), catalog.label("timer")) == (
        [Path("main.py")],
        "Timer",
    )


def test_a_folder_that_is_no_program_has_no_files() -> None:
    with pytest.raises(NoSuchProgram):
        OsirisPrograms(Osiris()).files("notes")


def test_a_folder_that_is_no_program_is_labelled_by_its_name() -> None:
    assert OsirisPrograms(Osiris()).label("notes") == "notes"


def test_commits_are_read_since_a_time() -> None:
    timer = OsirisProgram(manifest("timer"), CODE / "timer", "h1", None)

    commits = OsirisPrograms(Osiris(timer)).commits_since("timer", SINCE)

    assert commits == [("c1", "since 2026-12-04")]


@pytest.mark.parametrize(
    "fails",
    [ProgramError("gone"), CommandError(["git", "log"], 128)],
)
def test_a_folder_gone_or_never_a_program_has_no_commits(fails: Exception) -> None:
    """Crediting shell commits reads every folder a question touched (#219)."""
    assert OsirisPrograms(Osiris(fails=fails)).commits_since("x", SINCE) == []


def test_one_programs_label_is_read_from_its_own_manifest() -> None:
    """Not from a listing of all, which one broken manifest elsewhere stops."""
    timer = OsirisProgram(manifest("timer"), CODE / "timer", "h1", None)
    catalog = OsirisPrograms(Osiris(timer, fails=None))

    assert catalog.label_of("timer") == "Timer"


def test_a_folder_that_is_no_program_has_no_label_of_its_own() -> None:
    with pytest.raises(NoSuchProgram):
        OsirisPrograms(Osiris()).label_of("notes")
