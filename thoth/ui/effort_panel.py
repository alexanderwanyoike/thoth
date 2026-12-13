"""The effort panel the model button opens for a model with effort levels:
the level over the model's name, and a slider with a stop per level. What
it shows is decided in thoth/model_menu.py; this draws it."""

from collections.abc import Callable

from gi.repository import Gdk, Gtk, Pango

from thoth.engine import ModelRef
from thoth.model_menu import EffortView
from thoth.ui.badge import badge
from thoth.ui.maker_icon import maker_icon


class EffortPanel(Gtk.Box):
    def __init__(
        self,
        *,
        on_chosen: Callable[[ModelRef], object],
        on_models: Callable[[], object],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._on_chosen = on_chosen
        self._view: EffortView | None = None
        self._held = False
        #: The touch sequence holding the knob, if a finger holds it.
        self._finger: object | None = None
        self._dots: list[Gtk.Widget] = []
        self.add_css_class("harness-effort")
        self.level = Gtk.Label(xalign=0)
        self.level.add_css_class("harness-effort-level")
        self.model = Gtk.Label(
            xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=19
        )
        self.model.add_css_class("harness-meta")
        model_line = Gtk.Box(spacing=4)
        model_line.append(self.model)
        chevron = Gtk.Image(icon_name="go-next-symbolic", pixel_size=12)
        chevron.add_css_class("dim-label")
        model_line.append(chevron)
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        names.append(self.level)
        names.append(model_line)
        self._mark = Gtk.CenterBox(valign=Gtk.Align.CENTER)
        header = Gtk.Box(spacing=12)
        header.append(self._mark)
        header.append(names)
        self.other_model = Gtk.Button(
            child=header, hexpand=True, tooltip_text="Choose another model"
        )
        self.other_model.add_css_class("flat")
        self.other_model.connect("clicked", lambda _b: on_models())
        top = Gtk.Box(spacing=10)
        top.append(self.other_model)
        self.reset = Gtk.Button(
            icon_name="edit-undo-symbolic",
            tooltip_text="Back to Default",
            valign=Gtk.Align.CENTER,
        )
        self.reset.add_css_class("flat")
        self.reset.connect("clicked", lambda _b: self._rest_on(0))
        top.append(self.reset)
        self.append(top)
        self.slider = Gtk.Scale(draw_value=False, hexpand=True)
        # Unrounded, so the knob glides under the pointer between stops.
        self.slider.set_round_digits(-1)
        self.slider.add_css_class("harness-effort-slider")
        self.slider.connect("value-changed", self._moved)
        self.slider.connect("change-value", self._changed)
        # Captured before the slider's own drag, which claims the release.
        letting_go = Gtk.EventControllerLegacy(
            propagation_phase=Gtk.PropagationPhase.CAPTURE
        )
        letting_go.connect("event", self.on_pointer)
        self.slider.add_controller(letting_go)
        self.append(self.slider)

    def show_view(self, view: EffortView) -> None:
        self._view = None
        # A drag can end with no release, as when Escape closes the panel.
        self._held = False
        self._finger = None
        self.level.set_text(view.level)
        self.model.set_text(view.model)
        self.model.set_tooltip_text(view.model)
        self._mark.set_center_widget(badge(maker_icon(view.maker), view.model, 26))
        self.slider.set_range(0, len(view.stops) - 1)
        self.slider.set_increments(1, 1)
        self.slider.clear_marks()
        for stop in range(len(view.stops)):
            self.slider.add_mark(stop, Gtk.PositionType.BOTTOM, None)
        self._dots = _dots_over_track(self.slider)
        self.slider.set_value(view.chosen)
        self._view = view
        self._light_dots()

    def _light_dots(self) -> None:
        """Lighter on the filled track, and hidden under the knob."""
        value = self.slider.get_value()
        for stop, dot in enumerate(self._dots):
            dot.set_css_classes(
                [
                    name
                    for name, on in (
                        ("filled", stop < value),
                        ("under-knob", stop == value),
                    )
                    if on
                ]
            )

    def hold(self) -> None:
        """The pointer is down on the slider: the knob glides until let go."""
        self._held = True

    def _touched(self, kind: Gdk.EventType, finger: object) -> None:
        """Only the touch that took hold of the knob lets go of it."""
        if kind == Gdk.EventType.TOUCH_BEGIN:
            if self._finger is None:
                self._finger = finger
                self.hold()
            return
        if self._finger is None or finger != self._finger:
            return
        self._finger = None
        if kind == Gdk.EventType.TOUCH_END:
            self.let_go()
        else:
            self._put_back()

    def _put_back(self) -> None:
        """The system took the touch: back to the stop in use, choosing none."""
        self._held = False
        if self._view is not None:
            self.slider.set_value(self._view.chosen)

    def let_go(self) -> None:
        self._held = False
        self._rest_on(self.slider.get_value())

    def on_pointer(
        self, controller: Gtk.EventControllerLegacy, _event: Gdk.Event | None
    ) -> bool:
        # PyGObject can drop the signal argument, but GTK retains the live event.
        event = controller.get_current_event()
        assert event is not None
        match kind := event.get_event_type():
            case Gdk.EventType.BUTTON_PRESS:
                self.hold()
            case Gdk.EventType.BUTTON_RELEASE:
                self.let_go()
            case (
                Gdk.EventType.TOUCH_BEGIN
                | Gdk.EventType.TOUCH_END
                | Gdk.EventType.TOUCH_CANCEL
            ):
                self._touched(kind, event.get_event_sequence())
        return False

    def _changed(
        self, _slider: Gtk.Scale, _scroll: Gtk.ScrollType, value: float
    ) -> bool:
        """A key or the wheel rests on a stop at once; a held drag glides."""
        if self._held or self._view is None:
            return False
        self._rest_on(value)
        return True

    def _rest_on(self, value: float) -> None:
        view = self._view
        if view is None:
            return
        stop = view.nearest(value)
        self.slider.set_value(stop)
        model = view.choice_at(stop)
        if model is not None:
            self._view = view.kept_at(stop)
            self._on_chosen(model)

    def _moved(self, slider: Gtk.Scale) -> None:
        if self._view is not None:
            self._light_dots()
            self.level.set_text(
                self._view.stops[self._view.nearest(slider.get_value())].name
            )


def _dots_over_track(slider: Gtk.Scale) -> list[Gtk.Widget]:
    """The slider's marks, moved to draw after its track, so the fill does
    not hide them."""
    parts = {}
    child = slider.get_first_child()
    while child is not None:
        parts[child.get_css_name()] = child
        child = child.get_next_sibling()
    marks, trough = parts["marks"], parts["trough"]
    marks.insert_after(slider, trough)
    dots = []
    dot = marks.get_first_child()
    while dot is not None:
        dots.append(dot)
        dot = dot.get_next_sibling()
    return dots
