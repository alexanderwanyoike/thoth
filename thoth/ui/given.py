"""What the composition root gives the window, besides its Engine connection.

One object, because the window needs a dozen things that all come from the
same place and change together."""

from dataclasses import dataclass
from pathlib import Path

from osiris.apps.user_css import UserCss
from osiris.platform import CommandRunner, FileSystem
from osiris.platform.processes import Processes
from osiris.provision.upgrade import Upgrade

from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.settings import Models
from thoth.ui.engine_link import Connection, Hears, Subscriptions
from thoth.ui.tool_work import ConnectorWork, SkillWork
from thoth.unread import Unread


@dataclass(frozen=True)
class Given:
    files: FileSystem
    home: Path
    runner: CommandRunner
    processes: Processes
    uid: int
    #: The Default and Fallback models as saved when Thoth started.
    models: Models
    unread: Unread
    #: What the window restarts after (see thoth/upgrade.py).
    upgrades: tuple[Upgrade, ...]
    log: HarnessLog
    user_css: UserCss
    #: Built before the Engine connects; each connect gives it the Engine.
    harness: Harness
    #: What the window uses until the Engine connects.
    not_connected: Connection
    #: Where the window's jobs hear of each change, on the main loop.
    reports: Subscriptions
    #: Hears each Engine event and reports what it changes.
    hearing: Hears
    #: Reads, chooses, keeps and declines skills.
    skill_jobs: SkillWork
    #: Reads, saves and removes the person's MCP servers.
    connector_jobs: ConnectorWork
