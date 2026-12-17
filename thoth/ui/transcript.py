"""The Conversation as it reads: each turn's view in a scroller that follows
the newest text, with a rail to jump between questions."""

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

from gi.repository import Adw, GLib, Graphene, Gtk

from thoth.conversations import Turn
from thoth.markdown import InlineStyle
from thoth.rail import ticks
from thoth.ui.rail import Rail
from thoth.ui.turn_view import TurnView
from thoth.ui.videos import Videos

#: How many newest turns a long Conversation draws first on open.
INITIAL_WINDOW = 15
#: How many earlier turns each scroll-up or click adds.
WINDOW_STEP = 15
#: How many recent video-free Conversations keep their drawn views off-screen.
MAX_CACHED_SESSIONS = 4
#: Scroll offset from the top that triggers loading the previous window.
TOP_LOAD_THRESHOLD = 120.0


@dataclass
class _ParkedTranscript:
    box: Gtk.Box
    views: list[TurnView]
    window_start: int
    earlier: Gtk.Button | None
    scroll_value: float
    questions: tuple[str, ...]


def _set_scroll(adj: Gtk.Adjustment, value: float) -> bool:
    adj.set_value(value)
    return False


def _set_scroll_delta(adj: Gtk.Adjustment, old_value: float, old_upper: float) -> bool:
    adj.set_value(old_value + max(0.0, adj.get_upper() - old_upper))
    return False


def _make_box() -> Gtk.Box:
    return Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=18,
        valign=Gtk.Align.END,
        vexpand=True,
        margin_top=12,
        margin_bottom=12,
    )


def _has_video(turns: list[Turn]) -> bool:
    return any(
        att.mime.startswith("video/") for turn in turns for att in turn.attachments
    )


def _matches_cached(parked: _ParkedTranscript, turns: list[Turn]) -> bool:
    end = parked.window_start + len(parked.views)
    if len(turns) < end:
        return False
    shown = turns[parked.window_start : end]
    return tuple(turn.question for turn in shown) == parked.questions


class Transcript(Gtk.Overlay):
    def __init__(self, *, turns: Callable[[], list[Turn]], readable: int) -> None:
        """``turns`` gives the Conversation's turns as they are now; lines
        stay ``readable`` pixels long, however wide it is."""
        super().__init__(vexpand=True)
        self._turns = turns
        self._box = _make_box()
        self.views: list[TurnView] = []
        #: Index into turns of self.views[0]; earlier turns load on demand.
        self._window_start = 0
        self._earlier: Gtk.Button | None = None
        self._session: str | None = None
        self._cache: OrderedDict[str, _ParkedTranscript] = OrderedDict()
        self._last_has_video = False
        self._last_questions: tuple[str, ...] = ()
        self._last_make: Callable[[Turn], TurnView] | None = None
        self._last_style: InlineStyle | None = None
        self._last_scheme: object = None
        self._rail_idle = 0
        self._loading_earlier = False
        #: Restored views were drawn from the turns as they were when parked.
        self._restored = False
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
        view.connect("value-changed", self._on_scroll)
        view.connect("changed", self._on_changed)

    def _on_scroll(self, adjustment: Gtk.Adjustment) -> None:
        self._schedule_rail()
        if (
            self._window_start > 0
            and not self._loading_earlier
            and adjustment.get_value() < TOP_LOAD_THRESHOLD
            and adjustment.get_upper() > adjustment.get_page_size()
        ):
            self.load_earlier()

    def _on_changed(self, _adjustment: Gtk.Adjustment) -> None:
        self._schedule_rail()

    def _schedule_rail(self) -> None:
        if not self._rail_idle:
            self._rail_idle = GLib.idle_add(self._flush_rail)

    def _flush_rail(self) -> bool:
        self._rail_idle = 0
        self.update_rail()
        return False

    def switch_session(self, session: str | None, turns: list[Turn]) -> None:
        """Park the current video-free session and restore a cached one if any."""
        if session == self._session:
            return
        self._park_current()
        self._session = session
        if session is not None and (cached := self._cache.pop(session, None)):
            if _matches_cached(cached, turns):
                self._restore_cached(cached)
                return
            self._destroy_parked(cached)
        self._reset_active()

    def _park_current(self) -> None:
        for view in self.views:
            view.working.stop()
        if self._session is None or not self.views:
            return
        if self._last_has_video:
            self._reset_active()
            return
        scroll_val = self.scroller.get_vadjustment().get_value()
        self._cache[self._session] = _ParkedTranscript(
            box=self._box,
            views=self.views,
            window_start=self._window_start,
            earlier=self._earlier,
            scroll_value=scroll_val,
            questions=self._last_questions,
        )
        self._cache.move_to_end(self._session)
        while len(self._cache) > MAX_CACHED_SESSIONS:
            _, evicted = self._cache.popitem(last=False)
            self._destroy_parked(evicted)

    def _restore_cached(self, parked: _ParkedTranscript) -> None:
        self._box = parked.box
        self.views = parked.views
        self._window_start = parked.window_start
        self._earlier = parked.earlier
        self._last_has_video = False
        self._last_questions = parked.questions
        self._restored = True
        self.clamp.set_child(self._box)
        adj = self.scroller.get_vadjustment()
        GLib.idle_add(_set_scroll, adj, parked.scroll_value)

    @staticmethod
    def _destroy_parked(parked: _ParkedTranscript) -> None:
        for view in parked.views:
            view.working.stop()
            parked.box.remove(view)
        if parked.earlier is not None:
            parked.box.remove(parked.earlier)
        parked.views.clear()

    def _reset_active(self) -> None:
        self._box = _make_box()
        self.views = []
        self._window_start = 0
        self._earlier = None
        self.clamp.set_child(self._box)

    def draw(
        self,
        turns: list[Turn],
        make: Callable[[Turn], TurnView],
        style: InlineStyle,
        scheme: object,
        *,
        restyle: bool,
    ) -> None:
        self._last_make = make
        self._last_style = style
        self._last_scheme = scheme
        if restyle:
            self._clear_cache()
        if len(turns) < self._window_start + len(self.views):
            # The service's copy has fewer turns than are shown, so the views
            # no longer line up: a question refused or not confirmed before it
            # reached the service is not in that copy.
            self.clear()
        if not self.views and len(turns) > INITIAL_WINDOW:
            self._window_start = len(turns) - INITIAL_WINDOW
        self._sync_earlier_button()
        visible = turns[self._window_start :]
        self._last_has_video = _has_video(turns)
        self._last_questions = tuple(turn.question for turn in visible)
        fresh = 0 if self._restored else len(self.views)
        self._restored = False
        while len(self.views) < len(visible):
            view = make(visible[len(self.views)])
            self.views.append(view)
            self._box.append(view)
        newest = len(self.views) - 1
        for index, (view, turn) in enumerate(zip(self.views, visible, strict=False)):
            if restyle:
                view.restyle(turn, style, scheme)
            elif index >= min(fresh - 1, newest):
                # Turns added just now are drawn once; after that only the
                # newest can still be changing, and the one before it when a
                # waiting message has just ended it.
                view.update(turn, style, scheme)

    def _sync_earlier_button(self) -> None:
        if self._window_start <= 0:
            if self._earlier is not None:
                self._box.remove(self._earlier)
                self._earlier = None
            return
        label = (
            f"Show {self._window_start} earlier "
            f"question{'' if self._window_start == 1 else 's'}"
        )
        if self._earlier is None:
            button = Gtk.Button(label=label, halign=Gtk.Align.CENTER)
            button.add_css_class("flat")
            button.add_css_class("harness-meta")
            button.connect("clicked", lambda _b: self.load_earlier())
            self._box.prepend(button)
            self._earlier = button
        else:
            self._earlier.set_label(label)

    def load_earlier(self, *, target: int | None = None) -> None:
        """Materialize an earlier slice of turns at the top of the transcript."""
        if (
            self._window_start <= 0
            or self._last_make is None
            or self._last_style is None
        ):
            return
        turns = self._turns()
        new_start = (
            max(0, min(target, self._window_start - 1))
            if target is not None
            else max(0, self._window_start - WINDOW_STEP)
        )
        if new_start >= self._window_start:
            return
        self._loading_earlier = True
        try:
            adj = self.scroller.get_vadjustment()
            old_upper = adj.get_upper()
            old_value = adj.get_value()
            added: list[TurnView] = []
            anchor: Gtk.Widget | None = self._earlier
            for turn in turns[new_start : self._window_start]:
                view = self._last_make(turn)
                view.update(turn, self._last_style, self._last_scheme)
                if anchor is None:
                    self._box.prepend(view)
                else:
                    self._box.insert_child_after(view, anchor)
                anchor = view
                added.append(view)
            self.views = added + self.views
            self._window_start = new_start
            self._last_questions = tuple(
                turn.question for turn in turns[self._window_start :]
            )
            self._sync_earlier_button()
            if target is None:
                GLib.idle_add(_set_scroll_delta, adj, old_value, old_upper)
        finally:
            self._loading_earlier = False

    def redraw(self, turn: Turn, style: InlineStyle, scheme: object) -> None:
        """One answer on screen, which draw skips once it is not the newest."""
        visible = self._turns()[self._window_start :]
        for view, shown in zip(self.views, visible, strict=False):
            if shown is turn:
                view.update(turn, style, scheme)

    def _clear_cache(self) -> None:
        for parked in self._cache.values():
            self._destroy_parked(parked)
        self._cache.clear()

    def clear(self) -> None:
        if self._session is not None and (
            parked := self._cache.pop(self._session, None)
        ):
            self._destroy_parked(parked)
        for view in self.views:
            view.working.stop()
            self._box.remove(view)
        if self._earlier is not None:
            self._box.remove(self._earlier)
            self._earlier = None
        self.views = []
        self._window_start = 0

    def _tops(self) -> list[float]:
        """Where each question starts in the scrolled Conversation."""
        viewport = self.scroller.get_child()
        assert isinstance(viewport, Gtk.Viewport)
        content = viewport.get_child()
        assert content is not None
        shown = [
            view.compute_point(content, Graphene.Point())[1].y for view in self.views
        ]
        if not self._window_start:
            return shown
        return [0.0] * self._window_start + shown

    def update_rail(self) -> None:
        turns = self._turns()
        view = self.scroller.get_vadjustment()
        total, top, height = view.get_upper(), view.get_value(), view.get_page_size()
        # Shown where there is a length to find one's way in: questions to tell
        # apart, more than fits on one screen.
        shown = (
            self._window_start + len(self.views) == len(turns) > 1 and total > height
        )
        self.rail.set_visible(shown)
        if not shown:
            return
        self.rail.show_ticks(ticks(turns, self._tops(), total, top, height))

    def jump(self, index: int) -> None:
        if index < self._window_start:
            self.load_earlier(target=index)
            GLib.idle_add(self._jump_now, index)
            return
        self._jump_now(index)

    def _jump_now(self, index: int) -> bool:
        tops = self._tops()
        if 0 <= index < len(tops):
            self.scroller.get_vadjustment().set_value(max(tops[index] - 12, 0))
        return False

    def follow(self) -> None:
        """Keep the newest text in view, unless the reader has scrolled up."""
        adjustment = self.scroller.get_vadjustment()
        near_bottom = (
            adjustment.get_upper() - adjustment.get_page_size() - adjustment.get_value()
        ) < 80
        if near_bottom:
            GLib.idle_add(lambda: adjustment.set_value(adjustment.get_upper()))
