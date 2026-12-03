"""Builds Thoth and starts it. The launcher in apps/harness calls main()."""

import sys
import time

from osiris.platform import (
    FileSystem,
    Identity,
    RealFileSystem,
    SubprocessRunner,
    SystemIdentity,
    UrllibClient,
)

from thoth.bootstrap.connection import EngineConnection
from thoth.bootstrap.opencode import opencode_connector
from thoth.reviewer import write_reviewer
from thoth.rules import switch_on_task_list, write_starting_rules
from thoth.ui.app import Application

RECONNECT_SECONDS = 3


def build(files: FileSystem, identity: Identity) -> Application:
    connect = opencode_connector(
        files, identity, SubprocessRunner(sink=lambda _line: None), UrllibClient()
    )
    connection = EngineConnection(connect, wait=lambda: time.sleep(RECONNECT_SECONDS))
    return Application(connection)


def main() -> int:
    files, identity = RealFileSystem(), SystemIdentity()
    # The Engine reloads its config when it changes, so this holds for a
    # service already running too.
    write_starting_rules(files, identity.home)
    switch_on_task_list(files, identity.home)
    write_reviewer(files, identity.home)
    return int(build(files, identity).run(sys.argv))
