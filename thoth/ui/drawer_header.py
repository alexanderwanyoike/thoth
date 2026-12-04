"""The drawer's top bar: the sidebar and new Conversation buttons, the
Conversation's widgets, its title, the Canvas, Expand and settings."""

from collections.abc import Callable

from gi.repository import Gtk, Pango


class DrawerHeader(Gtk.Box):
    def __init__(
        self,
        *,
        untitled: str,
        on_new: Callable[[], object],
        on_expand: Callable[[Gtk.Button], None],
        on_settings: Callable[[], None],
    ) -> None:
        super().__init__(spacing=8)
        self.add_css_class("harness-header")
        self.sidebar_toggle = Gtk.ToggleButton(
            icon_name="sidebar-show-symbolic", tooltip_text="Conversations"
        )
        self.sidebar_toggle.add_css_class("flat")
        new = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="New conversation")
        new.add_css_class("flat")
        new.connect("clicked", lambda _b: on_new())
        self.title = Gtk.Label(
            label=untitled, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END
        )
        self.title.add_css_class("harness-title")
        settings = Gtk.Button(
            icon_name="open-menu-symbolic", tooltip_text="Providers and accounts"
        )
        settings.add_css_class("flat")
        settings.connect("clicked", lambda _b: on_settings())
        self.expand_button = Gtk.Button(
            icon_name="xsi-go-previous-symbolic", tooltip_text="Expand"
        )
        self.expand_button.add_css_class("flat")
        self.expand_button.connect("clicked", on_expand)
        # Shown only where the widgets can be: the window places them.
        self.panel_toggle = Gtk.ToggleButton(
            icon_name="view-grid-symbolic",
            tooltip_text="This Conversation",
            visible=False,
        )
        self.panel_toggle.add_css_class("flat")
        self.canvas_toggle = Gtk.ToggleButton(
            icon_name="sidebar-show-right-symbolic",
            tooltip_text="Canvas",
            sensitive=False,
        )
        self.canvas_toggle.add_css_class("flat")
        for part in (
            self.sidebar_toggle,
            new,
            self.panel_toggle,
            self.title,
            self.canvas_toggle,
            self.expand_button,
            settings,
        ):
            self.append(part)
