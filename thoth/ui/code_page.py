"""The Code page of the Canvas: one of a Program's files, read-only, and
opening it in Code to edit (ADR 0016)."""

from collections.abc import Callable
from pathlib import Path

from gi.repository import Gio, Gtk, GtkSource, Pango

from thoth.ui.file_icon import file_icon
from thoth.ui.program_file import ProgramFile


def code_page(
    file: ProgramFile,
    *,
    text: str,
    scheme: GtkSource.StyleScheme | None,
    open_in_code: Callable[[Path, Path], None],
) -> tuple[Gtk.Widget, GtkSource.View]:
    """A Program's file, read-only in the Theme's colours, under the path to
    it and a button that opens it in Code (ADR 0016)."""
    relative = file.relative
    buffer = GtkSource.Buffer(
        language=GtkSource.LanguageManager.get_default().guess_language(
            relative.name, None
        )
    )
    if scheme is not None:
        buffer.set_style_scheme(scheme)
    buffer.set_text(text)
    view = GtkSource.View(
        buffer=buffer,
        editable=False,
        cursor_visible=False,
        monospace=True,
        show_line_numbers=True,
        left_margin=16,
        right_margin=16,
        top_margin=16,
        bottom_margin=16,
        pixels_below_lines=3,
        wrap_mode=Gtk.WrapMode.WORD_CHAR,
    )
    view.add_css_class("harness-code")
    trail = " \u203a ".join((file.label, *relative.parts))
    where = Gtk.Label(
        label=trail, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.START
    )
    where.add_css_class("harness-meta")
    open_code = Gtk.Button(
        icon_name="document-edit-symbolic", tooltip_text="Open in Code"
    )
    open_code.add_css_class("flat")
    open_code.connect("clicked", lambda _b: open_in_code(file.folder, relative))
    bar = Gtk.Box(spacing=8)
    bar.add_css_class("harness-path")
    bar.append(file_icon(relative.name))
    bar.append(where)
    bar.append(open_code)
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    page.append(bar)
    page.append(
        Gtk.ScrolledWindow(
            child=view,
            vexpand=True,
            hexpand=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
        )
    )
    return page, view


def open_in_code(folder: Path, file: Path) -> None:
    """Code - OSS on the Program's folder, at the file being read."""
    Gio.Subprocess.new(
        ["code", str(folder), str(folder / file)], Gio.SubprocessFlags.NONE
    )
