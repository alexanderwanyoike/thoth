"""What the window needs from its Engine connection. The composition root
builds the connection; these are the window's own terms for it."""

from collections.abc import Callable
from typing import Protocol

from thoth.accounts import Accounts
from thoth.conversations import Contexts
from thoth.engine import Engine, Event
from thoth.permissions import Requests, SavedRules
from thoth.tools import Servers, SkillDetails, Skills


class ConnectedEngine(
    Engine, Skills, Servers, SkillDetails, Contexts, SavedRules, Requests, Protocol
):
    """The Engine ports the window uses, other than Accounts, which the
    connection gives as a separate property."""


class Connection(Protocol):
    """What one connection to the Engine gives the window."""

    @property
    def engine(self) -> ConnectedEngine: ...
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


class Hears(Protocol):
    def heard(self, event: Event) -> None:
        """Take an event from the Engine and report what it changes."""
        ...


class Subscriptions[Reported](Protocol):
    def subscribe(self, *subscribers: Callable[[Reported], None]) -> None: ...

    def deliver(self, change: Reported) -> None:
        """Pass a change to the subscribers now, from the main loop."""
        ...
