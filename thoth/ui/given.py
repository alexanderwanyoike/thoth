"""What the composition root gives the window, besides its Engine connection.

One object, because the window needs a dozen things that all come from the
same place and change together."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio

from thoth.conversations import (
    ConversationNotices,
    LiveConversations,
    Unread,
)
from thoth.permissions import (
    AdminCall,
)
from thoth.ui.engine_link import EngineListener
from thoth.ui.launches import Launches
from thoth.ui.look_parts import LookParts
from thoth.ui.placement import Extension
from thoth.ui.upgrade_restart import Upgraded
from thoth.way_in import Client, LocalAdmin


@dataclass(frozen=True)
class Given:
    home: Path
    live: LiveConversations
    notices: ConversationNotices
    unread: Unread
    #: The local helper's ingress; not part of the Screen client.
    local_admin: LocalAdmin
    #: The helper's D-Bus call, as the use case answers it.
    admin_call_of: Callable[[Gio.DBusMethodInvocation], AdminCall]
    #: What the window restarts after (see thoth/upgrade.py).
    upgrades: tuple[Upgraded, ...]
    #: Osiris's user sheet, kept loaded while the window runs.
    user_css: object
    look_parts: LookParts
    #: Service listener while both processes are still one.
    engine_listener: EngineListener
    client: Client
    #: Starts a prepared Program on this Screen.
    launcher: Launches
    #: The Cinnamon extension, which places the window.
    extension: Extension
