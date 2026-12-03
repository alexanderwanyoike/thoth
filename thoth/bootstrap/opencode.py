"""Connecting to opencode, the Engine Thoth ships with (Osiris ADR 0015)."""

from collections.abc import Callable

from osiris.platform import CommandRunner, FileSystem, HttpClient, Identity

from thoth.bootstrap.connection import Connected
from thoth.opencode import OpencodeAccounts, OpencodeEngine, locate


def opencode_connector(
    files: FileSystem, identity: Identity, runner: CommandRunner, http: HttpClient
) -> Callable[[], Connected]:
    """A restarted service has a new address and password, so each connect
    finds it again and builds adapters for it."""

    def connect() -> Connected:
        service = locate(files, identity, runner)
        return Connected(
            engine=OpencodeEngine(http, service),
            accounts=OpencodeAccounts(http, service),
            pid=service.pid,
        )

    return connect
