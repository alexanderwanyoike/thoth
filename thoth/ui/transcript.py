"""The Conversation as it reads: each turn's view in a scroller that follows
the newest text, with a rail to jump between questions."""

from collections.abc import Callable

from gi.repository import Adw, GLib, Graphene, Gtk

from thoth.conversations import Turn
from thoth.markdown import InlineStyle
from thoth.rail import ticks
from thoth.ui.rail import Rail
from thoth.ui.turn_view import TurnView
from thoth.ui.videos import Videos


class Transcript(Gtk.Overlay):
    def __init__(self, *, turns: Callable[[], list[Turn]], readable: int) -> None:
        """``turns`` gives the Conversation's turns as they are now; lines
        stay ``readable`` pixels long, however wide it is."""
        super().__init__(vexpand=True)
        self._turns = turns
        self._box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=18,
            valign=Gtk.Align.END,
            vexpand=True,
            margin_top=12,
            margin_bottom=12,
        )
        self.views: list[TurnView] = []
        #: Shared by every turn, as one video is open at a time.
        self.videos = Videos()
        self.clamp = Adw.Clamp(maximum_size=readable, child=self._box)
        self.scroller = Gtk.ScrolledWindow(
            child=self.clamp, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER
        )
        self.set_child(self.scroller)
        self.rail = Rail(on_jump=self.jump)
        self.rail.set_halign(Gtk.Align.END)
        self.rail.set_margin_top(12)
        self.rail.set_margin_bottom(12)
        # Clear of the scrollbar, which shows at the very edge while scrolling.
        self.rail.set_margin_end(10)
        self.add_overlay(self.rail)
        view = self.scroller.get_vadjustment()
        view.connect("value-changed", lambda _a: self.update_rail())
        view.connect("changed", lambda _a: self.update_rail())

    def draw(
        self,
        turns: list[Turn],
        make: Callable[[Turn], TurnView],
        style: InlineStyle,
        scheme: object,
        *,
        restyle: bool,
    ) -> None:
        if len(turns) < len(self.views):
            # The service's copy has fewer turns than are shown, so the views
            # no longer line up: a question refused or not confirmed before it
            # reached the service is not in that copy.
            self.clear()
        fresh = len(self.views)
        while len(self.views) < len(turns):
            view = make(turns[len(self.views)])
            self.views.append(view)
            self._box.append(view)
        newest = len(self.views) - 1
        for index, (view, turn) in enumerate(zip(self.views, turns, strict=False)):
            if restyle:
                view.restyle(turn, style, scheme)
            elif index >= min(fresh - 1, newest):
                # Turns added just now are drawn once; after that only the
                # newest can still be changing, and the one before it when a
                # waiting message has just ended it.
                view.update(turn, style, scheme)

    def redraw(self, turn: Turn, style: InlineStyle, scheme: object) -> None:
        """One answer on screen, which draw skips once it is not the newest."""
        # A view and its turn can differ in number for a moment, while one is added.
        for view, shown in zip(self.views, self._turns(), strict=False):
            if shown is turn:
                view.update(turn, style, scheme)

    def clear(self) -> None:
        for view in self.views:
            view.working.stop()
            self._box.remove(view)
        self.views = []

    def _tops(self) -> list[float]:
        """Where each question starts in the scrolled Conversation."""
        # Measured from the content the viewport scrolls, not the viewport,
        # which would give where each is on screen.
        viewport = self.scroller.get_child()
        assert isinstance(viewport, Gtk.Viewport)
        content = viewport.get_child()
        assert content is not None
        return [
            view.compute_point(content, Graphene.Point())[1].y for view in self.views
        ]

    def update_rail(self) -> None:
        turns = self._turns()
        view = self.scroller.get_vadjustment()
        total, top, height = view.get_upper(), view.get_value(), view.get_page_size()
        # Shown where there is a length to find one's way in: questions to tell
        # apart, more than fits on one screen.
        shown = len(self.views) == len(turns) > 1 and total > height
        self.rail.set_visible(shown)
        if not shown:
            return
        self.rail.show_ticks(ticks(turns, self._tops(), total, top, height))

    def jump(self, index: int) -> None:
        self.scroller.get_vadjustment().set_value(max(self._tops()[index] - 12, 0))

    def follow(self) -> None:
        """Keep the newest text in view, unless the reader has scrolled up."""
        adjustment = self.scroller.get_vadjustment()
        near_bottom = (
            adjustment.get_upper() - adjustment.get_page_size() - adjustment.get_value()
        ) < 80
        if near_bottom:
            GLib.idle_add(lambda: adjustment.set_value(adjustment.get_upper()))
