"""How the drawer changes its layout as it narrows."""

from gi.repository import Adw, Gtk

#: Narrower than this the drawer is Compact: the sidebar folds away behind its
#: toggle (CONTEXT.md).
COMPACT_BELOW = "max-width: 760sp"

#: Narrower than this there is no room for the Canvas; the cards under each
#: answer carry the same things.
NO_CANVAS_BELOW = "max-width: 1100sp"


def responsive(
    child: Gtk.Widget,
    *,
    canvas_toggle: Gtk.Widget,
    split: Adw.OverlaySplitView,
    sidebar_toggle: Gtk.Widget,
) -> Adw.BreakpointBin:
    """``child``, with no Canvas toggle when narrow and the sidebar folded
    away when Compact."""
    layout = Adw.BreakpointBin(child=child, width_request=320, height_request=360)
    # Of the breakpoints that match, libadwaita applies only the last added,
    # so the narrower one comes last and repeats the wider one's setters.
    no_canvas = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(NO_CANVAS_BELOW))
    compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(COMPACT_BELOW))
    for breakpoint in (no_canvas, compact):
        breakpoint.add_setter(canvas_toggle, "visible", False)
    compact.add_setter(split, "collapsed", True)
    compact.add_setter(sidebar_toggle, "active", False)
    layout.add_breakpoint(no_canvas)
    layout.add_breakpoint(compact)
    layout.set_vexpand(True)
    return layout
