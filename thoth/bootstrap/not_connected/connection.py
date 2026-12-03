from dataclasses import dataclass, field

from thoth.bootstrap.not_connected.accounts import NotConnectedAccounts
from thoth.bootstrap.not_connected.engine import NotConnectedEngine


@dataclass(frozen=True)
class NotConnected:
    """The window's connection before the Engine's first one, with no service."""

    engine: NotConnectedEngine = field(default_factory=NotConnectedEngine)
    accounts: NotConnectedAccounts = field(default_factory=NotConnectedAccounts)
    pid: int | None = None
    restarted: bool = False
