"""The Changes page of the Canvas: what one question changed, file by file,
and a comment on the lines picked (#194)."""

from collections.abc import Callable
from pathlib import Path

from gi.repository import Gtk, GtkSource, Pango

from thoth.engine import FileChange
from thoth.review import file_lines
from thoth.ui.file_icon import file_icon


def changes_page(
    files: tuple[FileChange, ...],
    on_comment: Callable[[str, tuple[int, int], str], None],
    scheme: GtkSource.StyleScheme | None,
) -> tuple[Gtk.Widget, GtkSource.View]:
    """A question's changed files, each one's patch under the list, and a
    comment on the lines picked."""
    buffer = GtkSource.Buffer(
        language=GtkSource.LanguageManager.get_default().get_language("diff")
    )
    if scheme is not None:
        buffer.set_style_scheme(scheme)
    view = GtkSource.View(
        buffer=buffer,
        editable=False,
        monospace=True,
        left_margin=12,
        right_margin=12,
        top_margin=12,
        bottom_margin=12,
        wrap_mode=Gtk.WrapMode.WORD_CHAR,
    )
    view.add_css_class("harness-code")
    shown: list[FileChange] = []

    def show(change: FileChange) -> None:
        shown[:] = [change]
        buffer.set_text(change.patch)

    listing = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
    listing.add_css_class("navigation-sidebar")
    for change in files:
        line = Gtk.Box(spacing=8)
        path = Path(change.path)
        line.append(file_icon(path.name))
        line.append(Gtk.Label(label=path.name, xalign=0))
        folder = Gtk.Label(
            label=str(path.parent) if path.parent != Path() else "",
            xalign=0,
            hexpand=True,
            ellipsize=Pango.EllipsizeMode.START,
        )
        folder.add_css_class("harness-meta")
        line.append(folder)
        for text, kind in (
            (f"+{change.additions}", "harness-count-added"),
            (f"\N{MINUS SIGN}{change.deletions}", "harness-count-removed"),
        ):
            count = Gtk.Label(label=text)
            count.add_css_class(kind)
            line.append(count)
        listing.append(Gtk.ListBoxRow(child=line))
    # A file's row is at the file's place in the list.
    listing.connect(
        "row-activated",
        lambda _l, row: show(files[row.get_index()]),
    )

    entry = Gtk.Entry(placeholder_text="Comment on the picked lines")

    def commented(_entry: Gtk.Entry) -> None:
        text = entry.get_text().strip()
        picked = buffer.get_selection_bounds()
        if not text or not shown:
            return
        if picked:
            first, last = picked[0].get_line() + 1, picked[1].get_line() + 1
        else:
            first = last = buffer.get_iter_at_mark(buffer.get_insert()).get_line() + 1
        lines = file_lines(shown[0].patch, first, last)
        if lines is None:
            return
        on_comment(shown[0].path, lines, text)
        entry.set_text("")

    entry.connect("activate", commented)
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    page.append(
        Gtk.ScrolledWindow(
            child=listing,
            max_content_height=160,
            propagate_natural_height=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
        )
    )
    page.append(
        Gtk.ScrolledWindow(
            child=view,
            vexpand=True,
            hexpand=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
        )
    )
    page.append(entry)
    if files:
        show(files[0])
        listing.select_row(listing.get_row_at_index(0))
    return page, view
