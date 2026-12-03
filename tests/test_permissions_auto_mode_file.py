"""Whether the person has turned on Auto mode, kept in a file."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.permissions.adapters.auto_mode_file import AUTO_MODE, AutoModeFile

HOME = Path("/home/tester")


def test_auto_mode_is_off_until_the_person_turns_it_on() -> None:
    assert not AutoModeFile(FakeFileSystem(), HOME).auto_mode()


def test_allowing_everything_is_kept() -> None:
    files = FakeFileSystem()
    AutoModeFile(files, HOME).turn(on=True)
    assert AutoModeFile(files, HOME).auto_mode()


def test_allowing_everything_can_be_turned_off_again() -> None:
    files = FakeFileSystem()
    setting = AutoModeFile(files, HOME)
    setting.turn(on=True)
    setting.turn(on=False)
    assert not setting.auto_mode()


def test_the_file_stays_where_it_was_in_osiris() -> None:
    """So a person who had it on stays in it."""
    assert AUTO_MODE == ".config/osiris/harness/allow-everything"
