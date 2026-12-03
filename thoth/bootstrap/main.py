"""Builds Thoth and starts it. The launcher in apps/harness calls main()."""

import os
import sys
import time

from osiris.apps.user_css import UserCss
from osiris.platform import (
    FileSystem,
    Identity,
    ProcFs,
    RealFileSystem,
    SubprocessRunner,
    SystemIdentity,
    UrllibClient,
)
from osiris.provision.upgrade import Upgrade
from osiris.records.tools import RECORD_FILE, ToolRecord

from thoth.bootstrap.connection import EngineConnection
from thoth.bootstrap.opencode import opencode_connector
from thoth.log import LOG_FILE, HarnessLog
from thoth.settings import load_models
from thoth.ui.app import Application
from thoth.ui.given import Given
from thoth.unread import Unread
from thoth.upgrade import MARKER as THOTH_MARKER

RECONNECT_SECONDS = 3


def watched_upgrades(files: FileSystem) -> tuple[Upgrade, ...]:
    """What the window restarts after: Osiris's setup and Thoth's (see
    thoth/upgrade.py)."""
    return Upgrade(files), Upgrade(files, THOTH_MARKER)


def build(files: FileSystem, identity: Identity) -> Application:
    home = identity.home
    runner = SubprocessRunner(sink=lambda _line: None)
    connect = opencode_connector(files, identity, runner, UrllibClient())
    connection = EngineConnection(connect, wait=lambda: time.sleep(RECONNECT_SECONDS))
    given = Given(
        files=files,
        home=home,
        runner=runner,
        processes=ProcFs(),
        uid=os.getuid(),
        models=load_models(files, home),
        unread=Unread(files, home),
        upgrades=watched_upgrades(files),
        log=HarnessLog(
            files, home / LOG_FILE, records=(ToolRecord(files, home / RECORD_FILE),)
        ),
        user_css=UserCss(home / ".config" / "gtk-4.0" / "gtk.css"),
    )
    return Application(connection, given)


def main() -> int:
    return int(build(RealFileSystem(), SystemIdentity()).run(sys.argv))
