"""What the composition root gives the window, besides its Engine connection.

One object, because the window needs a dozen things that all come from the
same place and change together."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio
from osiris.platform import CommandRunner, FileSystem

from thoth.changes import ProgramHistory
from thoth.conversations import (
    AskingChange,
    AskingJobs,
    Change,
    HistoryJobs,
    LiveConversations,
    Unread,
)
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import (
    AdminCall,
    AdminRequests,
    AutoModeSetting,
    PermissionJobs,
    TurnAutoMode,
)
from thoth.programs import ProgramCatalog, ProgramChange
from thoth.settings import Models
from thoth.ui.engine_link import Connection, Hears
from thoth.ui.look_parts import LookParts
from thoth.ui.media_work import MediaWork
from thoth.ui.placement import Extension
from thoth.ui.program_work import BackWork, ChangesWork, ProgramWork
from thoth.ui.subscriptions import Subscriptions
from thoth.ui.tool_work import ConnectorWork, SkillWork
from thoth.ui.upgrade_restart import Upgraded


@dataclass(frozen=True)
class Given:
    files: FileSystem
    home: Path
    runner: CommandRunner
    #: The Default and Fallback models as saved when Thoth started.
    models: Models
    live: LiveConversations
    unread: Unread
    #: Whether the person has turned Auto mode on.
    auto_mode_setting: AutoModeSetting
    #: Turns Auto mode on or off and says what that freed.
    turn_auto_mode: TurnAutoMode
    #: Answers approval and form cards, and reads and takes back saved rules.
    permission_jobs: PermissionJobs
    #: Asks for and answers admin passwords, each once.
    admin_requests: AdminRequests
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
    #: Where the window's jobs hear of each change, on the main loop.
    reports: Subscriptions[Change]
    #: Hears each Engine event and reports what it changes.
    hearing: Hears
    #: Ask, queue, send now, take back and stop.
    asking_jobs: AskingJobs
    #: Load the history, open a past Conversation, archive and delete.
    history_jobs: HistoryJobs
    #: Where the window hears what asking did.
    asking_reports: Subscriptions[AskingChange]
    #: Reads, chooses, keeps and declines skills.
    skill_jobs: SkillWork
    #: Reads, saves and removes the person's MCP servers.
    connector_jobs: ConnectorWork
    #: Tries, installs and fixes Programs, and holds each card's status.
    program_jobs: ProgramWork
    #: The Programs in ~/Code, as the cards, the Canvas and the picker read them.
    programs: ProgramCatalog
    #: What credits shell commits to the Programs a question worked on.
    program_history: ProgramHistory
    #: Where the window hears that a Program's card has a new status.
    program_reports: Subscriptions[ProgramChange]
    #: Reads the files a question changed, for the changes view.
    changes: ChangesWork
    #: Going back to before a question.
    going_back: BackWork
    #: The FAL key and the daily picture limit.
    media_settings: MediaWork
    #: The Cinnamon extension, which places the window.
    extension: Extension
