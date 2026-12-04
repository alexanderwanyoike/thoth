"""opencode's per-user service: finding it, and addressing a request to it."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path

from osiris.platform import CommandRunner, FileSystem, Identity

#: Where the service records its URL and password, relative to the home.
SERVICE_FILE = ".local/state/opencode/service.json"


@dataclass(frozen=True)
class Service:
    url: str
    password: str
    #: The service's process, which the agent's commands descend from.
    pid: int | None = None

    def headers(self) -> dict[str, str]:
        token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        return {"Authorization": f"Basic {token}"}


def locate(files: FileSystem, identity: Identity, runner: CommandRunner) -> Service:
    """The running service, started first if it is not.

    Starting is idempotent, and it rewrites the state file when an earlier
    service died, so it runs every time rather than trusting a file that may
    name a dead process.
    """
    runner.run("opencode", "service", "start", quiet=True)
    state = json.loads(files.read(identity.home / SERVICE_FILE))
    return Service(state["url"], state["password"], state.get("pid"))


#: Characters a URL query carries as they are; everything else is escaped.
_UNRESERVED = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
)


def in_folder(directory: Path) -> str:
    """The query naming the folder a request is about."""
    return f"?location%5Bdirectory%5D={_quoted(str(directory))}"


def _quoted(text: str) -> str:
    return "".join(
        chr(byte) if chr(byte) in _UNRESERVED else f"%{byte:02X}"
        for byte in text.encode()
    )
