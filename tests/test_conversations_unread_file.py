"""The unread Conversations are kept in a file in the person's home, so a
restart of the Harness keeps them."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.conversations.adapters.unread_file import UNREAD_FILE, UnreadFile

HOME = Path("/home/tester")


def test_nothing_is_unread_before_anything_is_kept() -> None:
    assert UnreadFile(FakeFileSystem(), HOME).sessions() == frozenset()


def test_what_is_kept_survives_a_restart_of_the_harness() -> None:
    files = FakeFileSystem()
    UnreadFile(files, HOME).keep(frozenset({"ses_2", "ses_1"}))

    assert UnreadFile(files, HOME).sessions() == frozenset({"ses_1", "ses_2"})
    assert files.read(HOME / UNREAD_FILE) == "ses_1\nses_2\n"


def test_the_file_stays_where_it_was_in_osiris() -> None:
    """So a machine moving to this package keeps the person's unread."""
    assert UNREAD_FILE == ".local/state/osiris/harness/unread"
