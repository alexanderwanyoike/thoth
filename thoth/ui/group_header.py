"""The header of a group of tabs in the Canvas: its tabs, small and
left-aligned, and its own actions (#194)."""

from collections.abc import Callable

from gi.repository import Adw, Gtk, Pango

from thoth.panels import Kind, Tab
from thoth.ui.file_icon import file_icon

#: The icon on each kind of tab but code, whose files show their own.
_TAB_ICONS = {
    Kind.CHANGES: "osiris-changes-symbolic",
    Kind.TERMINAL: "utilities-terminal-symbolic",
    Kind.BROWSER: "web-browser-symbolic",
}

#: The group headers that open another tab of their kind: icon and tooltip.
_NEW = {
    Kind.TERMINAL: ("list-add-symbolic", "New terminal"),
    Kind.BROWSER: ("list-add-symbolic", "New page"),
}


def group_header(
    kind: Kind,
    view: Adw.TabView,
    *,
    icon_of: Callable[[Adw.TabPage], Gtk.Image],
    new: Callable[[], None],
    close: Callable[[], None],
) -> tuple[Gtk.Widget, Callable[[], None]]:
    """The group's header, and how to draw its tabs again."""
    header = Gtk.Box(spacing=2)
    header.add_css_class("harness-group-header")
    tabs = Gtk.Box(spacing=2, hexpand=True)
    header.append(tabs)
    more = _NEW.get(kind)
    if more is not None:
        icon, tip = more
        add = Gtk.Button(icon_name=icon, tooltip_text=tip)
        add.add_css_class("flat")
        add.connect("clicked", lambda _b: new())
        header.append(add)
    shut = Gtk.Button(icon_name="window-close-symbolic", tooltip_text="Close")
    shut.add_css_class("flat")
    shut.connect("clicked", lambda _b: close())
    header.append(shut)

    def redraw(*_args: object) -> None:
        while (child := tabs.get_first_child()) is not None:
            tabs.remove(child)
        for index in range(view.get_n_pages()):
            page = view.get_nth_page(index)
            tabs.append(_group_tab(view, page, icon_of(page)))

    for signal in ("page-attached", "page-detached", "notify::selected-page"):
        view.connect(signal, redraw)
    view.connect(
        "page-attached", lambda _v, page, _i: page.connect("notify::title", redraw)
    )
    return header, redraw


def _group_tab(view: Adw.TabView, page: Adw.TabPage, icon: Gtk.Image) -> Gtk.Widget:
    tab = Gtk.Box(valign=Gtk.Align.CENTER)
    tab.add_css_class("harness-group-tab")
    if view.get_selected_page() is page:
        tab.add_css_class("selected")
    named = Gtk.Box(spacing=6)
    named.append(icon)
    named.append(
        Gtk.Label(
            label=page.get_title(),
            max_width_chars=24,
            ellipsize=Pango.EllipsizeMode.END,
        )
    )
    title = Gtk.Button(child=named)
    title.add_css_class("flat")
    title.connect("clicked", lambda _b: view.set_selected_page(page))
    shut = Gtk.Button(icon_name="window-close-symbolic", tooltip_text="Close tab")
    shut.add_css_class("flat")
    shut.add_css_class("harness-tab-close")
    shut.connect("clicked", lambda _b: view.close_page(page))
    tab.append(title)
    tab.append(shut)
    return tab


def tab_icon(tab: Tab | None) -> Gtk.Image:
    """A code tab's file's own icon, or its kind's."""
    if tab is not None and tab.kind is Kind.CODE:
        return file_icon(tab.title)
    return Gtk.Image(
        icon_name=_TAB_ICONS.get(
            tab.kind if tab else Kind.CODE, "text-x-generic-symbolic"
        )
    )
