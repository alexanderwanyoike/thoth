"""The Changes page shows the patch of the file picked in its list."""

from __future__ import annotations

from gi.repository import Gtk

from thoth.engine import FileChange
from thoth.ui.changes_page import changes_page

from .conftest import find

MAIN = FileChange("main.py", "modified", 1, 1, "--- a/main.py\n+++ b/main.py\n")
README = FileChange("README.md", "added", 1, 0, "--- /dev/null\n+++ b/README.md\n")


def test_a_file_picked_in_the_list_shows_its_own_patch() -> None:
    page, view = changes_page((MAIN, README), lambda *_: None, None)
    listing = find(page, Gtk.ListBox)

    listing.emit("row-activated", listing.get_row_at_index(1))

    buffer = view.get_buffer()
    shown = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
    assert shown == README.patch
