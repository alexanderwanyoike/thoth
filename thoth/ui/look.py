"""How the drawer looks: the Theme's colours, its light or dark, and the chosen
Skin, kept current.

The colours, the code scheme and the choice of Skin are decided in
thoth/style.py, where they are tested. This loads them into GTK and
reloads when the Theme or the Skin changes: the theme engine records the
current Theme in a file, and the Skin is named in another, so watching both
is all a live retint needs.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import engine
from gi.repository import Gdk, Gio, Gtk, GtkSource

from thoth.markdown import InlineStyle
from thoth.style import (
    HELD_CSS,
    MODEL_PICKER_CSS,
    SCHEME_FILE,
    SCHEME_ID,
    SKIN_FILE,
    code_font_css,
    colours_css,
    inline_style,
    skin_name,
    source_scheme,
)
from thoth.ui.look_parts import LookParts

# The repository, or /usr/share/thoth/lib on a machine.
REPO = Path(__file__).resolve().parents[2]

FALLBACK_THEME = "osiris-obsidian"


class Look:
    # Read from the Theme each reload, the first in the constructor.
    theme: dict[str, Any]
    style: InlineStyle

    def __init__(
        self, home: Path, changed: Callable[[], None], parts: LookParts
    ) -> None:
        self._home = home
        self._changed = changed
        self._provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        if display is not None:
            # Above the user sheet, so a Skin's whole-window rules cannot undo
            # the glass.
            Gtk.StyleContext.add_provider_for_display(
                display, self._provider, parts.user_sheet_priority + 1
            )
        self.scheme: GtkSource.StyleScheme | None = None
        self._monitors = [
            self._watch(Path(engine.STATE)),
            self._watch(home / SKIN_FILE),
        ]
        # libadwaita draws what the drawer's colours leave alone, such as a
        # message box's text, in its own light or dark.
        self._light_or_dark = parts.light_or_dark(Path(engine.STATE), engine.load)
        self.reload()

    def _watch(self, path: Path) -> Gio.FileMonitor:
        path.parent.mkdir(parents=True, exist_ok=True)
        monitor = Gio.File.new_for_path(str(path)).monitor_file(
            Gio.FileMonitorFlags.NONE, None
        )
        monitor.connect("changed", self._file_changed)
        return monitor

    def _file_changed(
        self,
        _monitor: Gio.FileMonitor,
        _file: Gio.File,
        _other: Gio.File | None,
        event: Gio.FileMonitorEvent,
    ) -> None:
        if event in (
            Gio.FileMonitorEvent.CHANGES_DONE_HINT,
            Gio.FileMonitorEvent.CREATED,
            Gio.FileMonitorEvent.DELETED,
        ):
            self.reload()
            self._changed()

    def _theme(self) -> dict[str, Any]:
        name = engine.current() or FALLBACK_THEME
        try:
            theme: dict[str, Any] = engine.load(name)
        except OSError, ValueError, KeyError:
            theme = engine.load(FALLBACK_THEME)
        return theme

    def _skin(self) -> str:
        try:
            chosen = (self._home / SKIN_FILE).read_text()
        except OSError:
            chosen = None
        name = skin_name(chosen)
        for directory in (
            REPO / "apps" / "harness" / "skins",
            Path("/usr/share/osiris/harness/skins"),
        ):
            path = directory / f"{name}.css"
            if path.is_file():
                return path.read_text()
        return ""

    def reload(self) -> None:
        theme = self._theme()
        self.theme = theme
        self.style = inline_style(theme)
        self._provider.load_from_string(
            colours_css(theme)
            + HELD_CSS
            + MODEL_PICKER_CSS
            + code_font_css(theme)
            + self._skin()
        )
        scheme_path = self._home / SCHEME_FILE
        scheme_path.parent.mkdir(parents=True, exist_ok=True)
        scheme_path.write_text(source_scheme(theme))
        manager = GtkSource.StyleSchemeManager.get_default()
        manager.force_rescan()
        self.scheme = manager.get_scheme(SCHEME_ID)
