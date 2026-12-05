"""A terminal in the Canvas's terminal group (#196): VTE, the embeddable GTK 4
terminal, running the person's shell in a Program's folder, in the Theme's
terminal colours and font. VTE draws no ligatures; the desktop's terminal,
ghostty, does."""

import contextlib
import os
import signal
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from gi.repository import Gdk, GLib, Pango, Vte

from thoth.ui.look_parts import Palette

#: The terminal's size, as ghostty's own.
FONT_SIZE = 11


def _rgba(hex_colour: str) -> Gdk.RGBA:
    colour = Gdk.RGBA()
    colour.parse(hex_colour)
    return colour


class Terminal(Vte.Terminal):
    def __init__(
        self,
        folder: Path,
        theme: Mapping[str, Any],
        palette: Palette,
    ) -> None:
        super().__init__(vexpand=True, hexpand=True)
        self._palette = palette
        self.add_css_class("harness-terminal")
        self.pid: int | None = None
        self.restyle(theme)
        self.spawn_async(
            Vte.PtyFlags.DEFAULT,
            str(folder),
            [Vte.get_user_shell()],
            None,
            GLib.SpawnFlags.DEFAULT,
            None,
            None,
            -1,
            None,
            self._spawned,
        )

    def _spawned(
        self,
        _terminal: Vte.Terminal,
        pid: int,
        error: GLib.Error | None,
        *_data: object,
    ) -> None:
        if error is None:
            self.pid = pid

    def restyle(self, theme: Mapping[str, Any]) -> None:
        """Follow a Theme change, as ghostty does."""
        colours = theme["colors"]
        mono = theme.get("ui", {}).get("mono", "monospace")
        self.set_font(Pango.FontDescription.from_string(f"{mono} {FONT_SIZE}"))
        self.set_colors(
            _rgba(colours["foreground"]),
            _rgba(colours["background"]),
            [_rgba(hex_colour) for hex_colour in self._palette(theme)],
        )
        self.set_color_cursor(_rgba(colours["accent"]))

    def close(self) -> None:
        """End the shell, as closing a terminal window does."""
        if self.pid is not None:
            with contextlib.suppress(ProcessLookupError):
                os.kill(self.pid, signal.SIGHUP)
