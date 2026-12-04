"""The cards a turn shows under its answer."""

from collections.abc import Callable
from dataclasses import dataclass

from gi.repository import Gtk

from thoth.conversations import Turn
from thoth.permissions import AdminRequest
from thoth.proposals import Proposal


@dataclass(frozen=True)
class TurnCards:
    """Each draws a card; a card with nothing here to draw it is not shown."""

    program: Callable[[str], Gtk.Widget]
    admin: Callable[[AdminRequest], Gtk.Widget] | None = None
    approval: Callable[[Turn], Gtk.Widget] | None = None
    form: Callable[[Turn], Gtk.Widget] | None = None
    proposal: Callable[[Proposal], Gtk.Widget] | None = None
