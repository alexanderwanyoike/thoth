"""Builds Thoth and starts it. The launcher in apps/harness calls main()."""

import sys
import time

from osiris.platform import (
    RealFileSystem,
    SubprocessRunner,
    SystemIdentity,
    UrllibClient,
)

from thoth.bootstrap.connection import EngineConnection
from thoth.bootstrap.opencode import opencode_connector
from thoth.ui.app import Application

RECONNECT_SECONDS = 3


def main() -> int:
    connect = opencode_connector(
        RealFileSystem(),
        SystemIdentity(),
        SubprocessRunner(sink=lambda _line: None),
        UrllibClient(),
    )
    connection = EngineConnection(connect, wait=lambda: time.sleep(RECONNECT_SECONDS))
    return int(Application(connection).run(sys.argv))
