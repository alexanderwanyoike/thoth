from typing import Protocol

from gi.repository import Gtk

from thoth.ui.launches import Launches
from thoth.way_in import WorkspaceClient


class ProgramCardHost(Protocol):
    launcher: Launches

    def programs(self) -> WorkspaceClient: ...

    def window(self) -> Gtk.Widget: ...
