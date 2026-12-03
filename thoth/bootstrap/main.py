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
from thoth.ui.app import Application

RECONNECT_SECONDS = 3


def build(files: FileSystem, identity: Identity) -> Application:
    connect = opencode_connector(
        files, identity, SubprocessRunner(sink=lambda _line: None), UrllibClient()
    )
    connection = EngineConnection(connect, wait=lambda: time.sleep(RECONNECT_SECONDS))
    return Application(connection)


def main() -> int:
    return int(build(RealFileSystem(), SystemIdentity()).run(sys.argv))
