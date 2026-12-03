"""What the window needs from its Engine connection. The composition root
builds the connection; these are the window's own terms for it."""

from typing import Protocol

from thoth.accounts import Accounts
from thoth.engine import Event
from thoth.opencode import OpencodeEngine


class Connection(Protocol):
    """What one connection to the Engine gives the window."""

    # The window uses the adapter's Skills, servers and context too, until
    # those have ports of their own.
    @property
    def engine(self) -> OpencodeEngine: ...
    @property
    def accounts(self) -> Accounts: ...
    @property
    def pid(self) -> int | None: ...
    @property
    def restarted(self) -> bool:
        """A new service, not the one the last connect found."""
        ...


class EngineListener(Protocol):
    def engine_connected(self, connected: Connection) -> None: ...
    def engine_event(self, event: Event) -> None: ...
    def engine_unreachable(self, message: str) -> None: ...


class EngineLink(Protocol):
    def run(self, listener: EngineListener) -> None:
        """Tell the listener about the Engine for as long as Thoth runs."""
        ...
