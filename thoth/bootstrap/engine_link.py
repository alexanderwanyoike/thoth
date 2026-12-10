"""The ports of an Engine connection and its listener."""

from typing import Protocol

from thoth.accounts import Accounts
from thoth.conversations import Contexts
from thoth.engine import Engine, Event
from thoth.permissions import Requests, SavedRules
from thoth.tools import Servers, SkillDetails, Skills


class ConnectedEngine(
    Engine, Skills, Servers, SkillDetails, Contexts, SavedRules, Requests, Protocol
):
    """The Engine ports the service uses, other than Accounts, which the
    connection gives as a separate property."""


class Connection(Protocol):
    """What one connection to the Engine gives the service."""

    @property
    def engine(self) -> ConnectedEngine: ...
    @property
    def accounts(self) -> Accounts: ...
    @property
    def pid(self) -> int | None: ...


class EngineListener(Protocol):
    def engine_connected(self, connected: Connection) -> None: ...
    def engine_event(self, event: Event) -> None: ...
    def engine_unreachable(self, message: str) -> None: ...
