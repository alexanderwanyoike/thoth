"""The model menu under the message box (#222): a search over the models the
person's accounts reach, each with its maker's icon, the Providers pinned
below. What it lists, in what order, and whose icon each wears is decided in
thoth/model_menu.py; this draws it."""

from collections.abc import Callable

from gi.repository import Gdk, Gtk, Pango

from thoth.accounts import ModelInfo
from thoth.engine import ModelRef
from thoth.model_menu import (
    EffortChoice,
    KnownModels,
    effort_levels,
    in_menu_order,
    maker_of,
    narrowed,
)
from thoth.ui.badge import badge
from thoth.ui.list_moves import move
from thoth.ui.maker_icon import maker_icon
from thoth.ui.model_row import ModelRow

#: Rows shown before the list scrolls.
ROWS = 8
#: The list takes its rows' minimum width, which an ellipsized label would
#: otherwise leave at almost nothing.
NAME_CHARS = 15
PROVIDER_CHARS = 16
MOVES = {Gdk.KEY_Down: 1, Gdk.KEY_Up: -1}
CHOOSES = (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
#: The open menu grabs the keyboard. Letting go on Super, before the key it
#: leads, hands every desktop shortcut back without knowing which they are.
SUPER = (Gdk.KEY_Super_L, Gdk.KEY_Super_R)
#: Levels to a line: Default and five levels in two short lines, as a line
#: of all six is wider than the menu.
LEVELS_PER_LINE = 3


def _lead(info: ModelInfo) -> Gtk.Widget:
    return badge(maker_icon(maker_of(info.family)), info.name, 16)


class ModelMenu(Gtk.Box):
    def __init__(
        self,
        *,
        on_chosen: Callable[[ModelRef], None],
        on_providers: Callable[[], None],
        on_close: Callable[[], None],
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._on_chosen = on_chosen
        self._on_providers = on_providers
        self._on_close = on_close
        self._models: list[ModelInfo] = []
        self._providers: dict[str, str] = {}
        self.search = Gtk.SearchEntry(placeholder_text="Search models")
        self.search.connect("changed", lambda _e: self._narrow())
        # Captured before the search's own Escape, which only clears it.
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.search.add_controller(keys)
        anywhere = Gtk.EventControllerKey(
            propagation_phase=Gtk.PropagationPhase.CAPTURE
        )
        anywhere.connect("key-pressed", self._super)
        self.add_controller(anywhere)
        self.append(self.search)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.list.add_css_class("navigation-sidebar")
        self.list.connect(
            "row-activated", lambda _l, row: self._on_chosen(row.model.ref)
        )
        # The chosen row follows the pointer, so only one row is ever lit.
        pointer = Gtk.EventControllerMotion()
        pointer.connect("motion", self._pointed)
        self.list.add_controller(pointer)
        self.card = Gtk.ScrolledWindow(
            child=self.list,
            propagate_natural_height=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
        )
        self.append(self.card)
        self.levels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.append(self.levels)
        self.providers = Gtk.Button(
            child=Gtk.Label(label="Providers and accounts…", xalign=0)
        )
        self.providers.add_css_class("flat")
        self.providers.connect("clicked", lambda _b: self._on_providers())
        self.append(self.providers)

    def show_models(
        self,
        models: list[ModelInfo],
        in_use: ModelRef | None,
        providers: dict[str, str],
    ) -> None:
        """The models in the menu's order; ``providers`` names each by id."""
        self._models = in_menu_order(models, in_use)
        self._providers = providers
        self._narrow()
        known = KnownModels(tuple(models), tuple(providers.items()))
        self._show_levels(effort_levels(in_use, known))

    def _show_levels(self, levels: tuple[EffortChoice, ...]) -> None:
        """The levels of the model in use, under a heading, a few to a line."""
        while (old := self.levels.get_first_child()) is not None:
            self.levels.remove(old)
        self.levels.set_visible(bool(levels))
        heading = Gtk.Label(label="Effort", xalign=0)
        heading.add_css_class("harness-meta")
        self.levels.append(heading)
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=4, row_spacing=4)
        for index, level in enumerate(levels):
            button = Gtk.ToggleButton(label=level.name, active=level.chosen)
            button.add_css_class("flat")
            grid.attach(button, index % LEVELS_PER_LINE, index // LEVELS_PER_LINE, 1, 1)
        self.levels.append(grid)

    def _narrow(self) -> None:
        self.list.remove_all()
        for info in narrowed(self._models, self.search.get_text(), self._providers):
            self.list.append(ModelRow(info, self._row(info)))
        first = self.list.get_row_at_index(0)
        self.list.select_row(first)
        if first is not None:
            # As tall as the Skin draws a row, so it is rows that show.
            one = first.measure(Gtk.Orientation.VERTICAL, -1)[1]
            self.card.set_max_content_height(ROWS * one)

    def _row(self, info: ModelInfo) -> Gtk.Widget:
        box = Gtk.Box(spacing=8)
        box.append(_lead(info))
        box.append(
            Gtk.Label(
                label=info.name,
                xalign=0,
                hexpand=True,
                width_chars=NAME_CHARS,
                ellipsize=Pango.EllipsizeMode.END,
            )
        )
        named = self._providers.get(info.ref.provider, info.ref.provider)
        provider = Gtk.Label(label=named)
        if len(named) > PROVIDER_CHARS:
            provider.set_width_chars(PROVIDER_CHARS)
            provider.set_max_width_chars(PROVIDER_CHARS)
            provider.set_ellipsize(Pango.EllipsizeMode.END)
        provider.add_css_class("dim-label")
        box.append(provider)
        return box

    def key(
        self,
        _controller: Gtk.EventControllerKey,
        keyval: int,
        _code: int,
        _state: Gdk.ModifierType,
    ) -> bool:
        row = self.list.get_selected_row()
        if keyval in MOVES and row is not None:
            move(self.list, self.card, MOVES[keyval])
            return True
        if keyval in CHOOSES and isinstance(row, ModelRow):
            self._on_chosen(row.model.ref)
            return True
        if keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False

    def _super(
        self,
        _controller: Gtk.EventControllerKey,
        keyval: int,
        _code: int,
        _state: Gdk.ModifierType,
    ) -> bool:
        if keyval in SUPER:
            self._on_close()
        return False

    def _pointed(
        self, _controller: Gtk.EventControllerMotion, _x: float, y: float
    ) -> None:
        row = self.list.get_row_at_y(int(y))
        if row is not None and row is not self.list.get_selected_row():
            self.list.select_row(row)
