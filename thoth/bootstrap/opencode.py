"""Connecting to opencode, the Engine Thoth ships with (Osiris ADR 0015)."""

from collections.abc import Callable

from osiris.platform import CommandRunner, FileSystem, HttpClient, Identity

from thoth.bootstrap.connection import Connected
from thoth.opencode import OpencodeAccounts, OpencodeEngine, Service, locate
from thoth.reviewer import write_reviewer
from thoth.rules import switch_on_task_list, write_starting_rules


def opencode_connector(
    files: FileSystem, identity: Identity, runner: CommandRunner, http: HttpClient
) -> Callable[[], Connected]:
    """A restarted service has a new address and password, so each connect
    finds it again and builds adapters for it. The config is written first,
    on each connect: the Engine reloads it when it changes, and a config that
    cannot be written is then the Engine problem the window shows."""

    last: Service | None = None

    def connect() -> Connected:
        nonlocal last
        write_starting_rules(files, identity.home)
        switch_on_task_list(files, identity.home)
        write_reviewer(files, identity.home)
        service = locate(files, identity, runner)
        # Each start of the service gives it a new address and password.
        restarted = service != last
        last = service
        return Connected(
            engine=OpencodeEngine(http, service),
            accounts=OpencodeAccounts(http, service),
            pid=service.pid,
            restarted=restarted,
        )

    return connect
