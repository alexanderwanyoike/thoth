"""What the composition root gives the window, besides its Engine connection.

One object, because the window needs a dozen things that all come from the
same place and change together."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio
from osiris.platform import CommandRunner, FileSystem

from thoth.conversations import (
    ConversationNotices,
    LiveConversations,
    Unread,
)
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import (
    AdminCall,
)
from thoth.programs import ProgramCatalog
from thoth.ui.engine_link import Connection, Hears
from thoth.ui.launches import Launches
from thoth.ui.look_parts import LookParts
from thoth.ui.placement import Extension
from thoth.ui.upgrade_restart import Upgraded
from thoth.way_in import Client, LocalAdmin


@dataclass(frozen=True)
class Given:
    files: FileSystem
    home: Path
    runner: CommandRunner
    live: LiveConversations
    notices: ConversationNotices
    unread: Unread
    #: The local helper's ingress; not part of the Screen client.
    local_admin: LocalAdmin
    #: The helper's D-Bus call, as the use case answers it.
    admin_call_of: Callable[[Gio.DBusMethodInvocation], AdminCall]
    #: What the window restarts after (see thoth/upgrade.py).
    upgrades: tuple[Upgraded, ...]
    log: HarnessLog
    #: Osiris's user sheet, kept loaded while the window runs.
    user_css: object
    look_parts: LookParts
    #: Built before the Engine connects; each connect gives it the Engine.
    harness: Harness
    #: What the window uses until the Engine connects.
    not_connected: Connection
    #: Hears each Engine event and reports what it changes.
    hearing: Hears
    client: Client
    #: Starts a prepared Program on this Screen.
    launcher: Launches
    #: The Programs in ~/Code, as the cards, the Canvas and the picker read them.
    programs: ProgramCatalog
    #: The Cinnamon extension, which places the window.
    extension: Extension
