"""Connecting to opencode, the Engine Thoth ships with (Osiris ADR 0015)."""

from collections.abc import Callable

from osiris.platform import CommandRunner, FileSystem, HttpClient, Identity

from thoth.accounts.adapters.opencode import OpencodeAccounts
from thoth.bootstrap.connection import Connected
from thoth.engine.adapters.opencode import (
    OpencodeEngine,
    Service,
    ServiceClient,
    locate,
)
from thoth.engine.adapters.opencode.reviewer import write_reviewer
from thoth.engine.adapters.opencode.rules import (
    switch_on_task_list,
    write_starting_rules,
)


def opencode_connector(
    files: FileSystem, identity: Identity, runner: CommandRunner, http: HttpClient
) -> Callable[[], Connected]:
    """Each connect finds the service again and builds adapters for it. The
    config is written first, on each connect: the Engine reloads it when it
    changes, and a config that cannot be written is then the Engine problem
    the window shows. Thoth ADR 0004 says how it tells a restart."""

    last: Service | None = None

    def connect() -> Connected:
        nonlocal last
        write_starting_rules(files, identity.home)
        switch_on_task_list(files, identity.home)
        write_reviewer(files, identity.home)
        service = locate(files, identity, runner)
        restarted = service != last
        last = service
        client = ServiceClient(http, service)
        return Connected(
            engine=OpencodeEngine(client),
            accounts=OpencodeAccounts(client),
            pid=service.pid,
            restarted=restarted,
        )

    return connect
