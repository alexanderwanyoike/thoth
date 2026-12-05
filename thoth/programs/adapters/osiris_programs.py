"""Osiris's Programs, read into Thoth's own values, so besides the
composition root only this adapter knows Osiris's types."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from osiris.platform.process import CommandError
from osiris.programs.manifest import GENERIC_ICON
from osiris.programs.programs import (
    Program as OsirisProgram,
    ProgramError,
    Programs,
    State,
)

from thoth.programs.domain.installed import Installed
from thoth.programs.domain.no_such_program import NoSuchProgram
from thoth.programs.domain.program import Program

_INSTALLED = {
    State.NOT_INSTALLED: Installed.NOT_INSTALLED,
    State.OUT_OF_DATE: Installed.OUT_OF_DATE,
    State.UP_TO_DATE: Installed.UP_TO_DATE,
}


def _program(found: OsirisProgram) -> Program:
    manifest = found.manifest
    return Program(
        name=manifest.name,
        label=manifest.label,
        description=manifest.description,
        icon_file=found.source / manifest.icon if manifest.icon else None,
        icon_name=GENERIC_ICON,
        run=manifest.run,
        source=found.source,
        installed=_INSTALLED[found.state],
    )


class OsirisPrograms:
    """The window's catalog, and the history that credits shell commits."""

    def __init__(self, programs: Programs) -> None:
        self._programs = programs

    def programs(self) -> list[Program]:
        return [_program(found) for found in self._programs.programs()]

    def files(self, name: str) -> list[Path]:
        try:
            return self._programs.files(name)
        except ProgramError as error:
            raise NoSuchProgram(name) from error

    def label_of(self, name: str) -> str:
        try:
            return self._programs.manifest(name).label
        except ProgramError as error:
            raise NoSuchProgram(name) from error

    def label(self, name: str) -> str:
        """The folder's name when it is no Program."""
        try:
            return self._programs.label(name)
        except ProgramError:
            return name

    def commits_since(self, name: str, since: datetime) -> list[tuple[str, str]]:
        """A folder gone, or never a Program, has no commits to credit, so one
        such folder never keeps the others from being credited (#219)."""
        try:
            return self._programs.commits_since(name, since)
        except CommandError, ProgramError:
            return []
