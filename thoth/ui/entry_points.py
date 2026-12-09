"""The desktop's ways into the window, each a Gio action on the application.
Two are Entry points, Super+A and starting a Conversation in a folder with
or without a request written in the message box; the other is a
notification clicked, which opens its Conversation."""

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from gi.repository import Gio, GLib

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class EntryHost(Protocol):
    """What the Entry points read of the application, each time, as tests
    replace the application's own methods the actions call."""

    def window(self) -> Drawer: ...

    @property
    def drawer_open(self) -> bool: ...

    @property
    def service_reached(self) -> bool: ...

    def toggle(self) -> None: ...

    def summon(self) -> None: ...

    def open_past(self, session: str) -> None: ...

    def open_conversation(self, session: str) -> None: ...

    def start_in(self, folder: Path, draft: str | None = None) -> None: ...

    def start_waiting(self) -> bool: ...

    def new_conversation(self, folder: Path | None = None) -> bool: ...


class EntryPoints:
    def __init__(self, host: EntryHost) -> None:
        self._host = host
        #: An Entry point's folder and draft, until it can be started.
        self._waiting: tuple[Path, str | None] | None = None
        self._opening: str | None = None

    def actions(self) -> list[Gio.SimpleAction]:
        """The actions `gapplication action` and notifications activate."""
        host = self._host
        show = Gio.SimpleAction.new("show", None)
        show.connect("activate", lambda *_: host.toggle())
        opening = Gio.SimpleAction.new("open-conversation", GLib.VariantType.new("s"))
        opening.connect(
            "activate",
            lambda _action, session: host.open_conversation(session.get_string()),
        )
        starting = Gio.SimpleAction.new(
            "new-conversation-in", GLib.VariantType.new("s")
        )
        starting.connect(
            "activate", lambda _action, folder: host.start_in(Path(folder.get_string()))
        )
        drafting = Gio.SimpleAction.new(
            "new-conversation-in-with", GLib.VariantType.new("(ss)")
        )
        drafting.connect(
            "activate", lambda _action, given: host.start_in(Path(given[0]), given[1])
        )
        return [show, opening, starting, drafting]

    def open_conversation(self, session: str) -> None:
        """What a notification opens when clicked: the drawer, on its
        Conversation."""
        if not self._host.drawer_open:
            self._host.summon()
        self._opening = session
        self.start_waiting()

    def start_in(self, folder: Path, draft: str | None = None) -> None:
        """An Entry point: the drawer, on a new Conversation in folder's Project,
        with a request written in the input but not sent."""
        if not (folder.is_absolute() and folder.is_dir()):
            return
        if not self._host.drawer_open:
            self._host.summon()
        self._waiting = (folder, draft)
        self._host.start_waiting()

    def start_waiting(self) -> bool:
        """Start the Entry point given, once the Conversation on screen can be
        left."""
        if self._opening is not None:
            if self._host.service_reached:
                session, self._opening = self._opening, None
                self._host.open_past(session)
            return False
        if self._waiting is None:
            return False
        folder, draft = self._waiting
        if not self._host.new_conversation(folder):
            return False
        self._waiting = None
        if draft:
            self._host.window().draft(draft)
        return False
