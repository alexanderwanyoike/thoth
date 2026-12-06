from typing import Protocol

from gi.repository import Gtk

from thoth.programs import ProgramCatalog
from thoth.ui.launches import Launches


class ProgramCardHost(Protocol):
    launcher: Launches

    def programs(self) -> ProgramCatalog: ...

    def window(self) -> Gtk.Widget: ...
