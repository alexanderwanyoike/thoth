"""The Canvas's file tree: each Program's files, folders opening in place."""

from collections.abc import Callable
from pathlib import Path

from gi.repository import Gtk, Pango

from thoth.file_tree import Node, tree
from thoth.ui.file_icon import file_icon


class ProgramTree(Gtk.ListBox):
    """Each Program under its label; a file opens with ``open_file``."""

    def __init__(self, open_file: Callable[[Path, Path], None]) -> None:
        super().__init__(selection_mode=Gtk.SelectionMode.SINGLE)
        self.add_css_class("navigation-sidebar")
        self._open_file = open_file
        #: A folder's rows, by the folder's row; and what a file's row opens.
        self._inside: dict[Gtk.ListBoxRow, list[Gtk.ListBoxRow]] = {}
        self._opens: dict[Gtk.ListBoxRow, tuple[Path, Path]] = {}
        self.connect("row-activated", self._activated)

    def fill(self, programs: list[tuple[Path, str, list[Path]]]) -> None:
        """Each folder, label and file list, in place of what was shown."""
        self.remove_all()
        self._inside.clear()
        self._opens.clear()
        for folder, label, files in programs:
            heading = Gtk.ListBoxRow(
                activatable=False,
                selectable=False,
                child=Gtk.Label(label=label, xalign=0),
            )
            heading.add_css_class("harness-tree-heading")
            self.append(heading)
            self._add_nodes(folder, tree(files), depth=0)

    def _add_nodes(
        self, folder: Path, nodes: tuple[Node, ...], depth: int
    ) -> list[Gtk.ListBoxRow]:
        """Rows for ``nodes``, a folder's contents hidden until it opens."""
        rows: list[Gtk.ListBoxRow] = []
        for node in nodes:
            row = Gtk.ListBoxRow(child=_tree_line(node, depth), visible=depth == 0)
            self.append(row)
            rows.append(row)
            if node.folder:
                self._inside[row] = self._add_nodes(folder, node.children, depth + 1)
                row.add_css_class("harness-tree-folder")
            else:
                self._opens[row] = (folder, node.path)
        return rows

    def _activated(self, _tree: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        opens = self._opens.get(row)
        if opens is not None:
            self._open_file(*opens)
            return
        inside = self._inside.get(row, [])
        self._show_inside(inside, not (inside and inside[0].get_visible()))

    def _show_inside(self, rows: list[Gtk.ListBoxRow], shown: bool) -> None:
        """Open a folder to its own contents, or close it and every folder in
        it."""
        for row in rows:
            row.set_visible(shown)
            if not shown:
                self._show_inside(self._inside.get(row, []), False)


def _tree_line(node: Node, depth: int) -> Gtk.Widget:
    """A file or folder's icon and name, indented by how deep it is."""
    if node.folder:
        icon = Gtk.Image(icon_name="folder-symbolic")
    else:
        icon = file_icon(node.name)
    line = Gtk.Box(spacing=8, margin_start=14 * depth)
    line.append(icon)
    line.append(
        Gtk.Label(label=node.name, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
    )
    return line
