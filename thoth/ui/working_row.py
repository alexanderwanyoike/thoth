"""The row that says what Osiris is doing while it answers, and for how long."""

from collections.abc import Callable

from gi.repository import GLib, Gtk, Pango

from thoth.activity import elapsed


class WorkingRow(Gtk.Box):
    """While Osiris works: a pulse, what it is doing, and how long it has been."""

    def __init__(self, clock: Callable[[], float]):
        super().__init__(spacing=10, halign=Gtk.Align.START, visible=False)
        self.add_css_class("harness-working")
        dots = Gtk.Box(spacing=4, valign=Gtk.Align.CENTER)
        dots.add_css_class("harness-dots")
        for _ in range(3):
            dot = Gtk.Box(valign=Gtk.Align.CENTER)
            dot.add_css_class("harness-dot")
            dots.append(dot)
        self._doing = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self._doing.add_css_class("harness-doing")
        self._elapsed = Gtk.Label(xalign=0)
        self._elapsed.add_css_class("harness-meta")
        self._elapsed.add_css_class("harness-elapsed")
        self.append(dots)
        self.append(self._doing)
        self.append(self._elapsed)
        self._clock = clock
        self._since = clock()
        self._timer = 0

    def show_doing(self, doing: str) -> None:
        self._doing.set_text(doing)
        self._tick()
        self.set_visible(True)
        if not self._timer:
            self._timer = GLib.timeout_add_seconds(1, self._tick)

    def stop(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        self.set_visible(False)

    @property
    def ticking(self) -> bool:
        return bool(self._timer)

    def _tick(self) -> bool:
        self._elapsed.set_text(elapsed(self._clock() - self._since))
        return True
