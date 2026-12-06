from collections.abc import Callable
from typing import Protocol

from thoth.conversations import AskingChange, Change
from thoth.way_in.accounts_client import AccountsClient
from thoth.way_in.asking_client import AskingClient
from thoth.way_in.back_client import BackClient
from thoth.way_in.cards_client import CardsClient
from thoth.way_in.history_client import HistoryClient
from thoth.way_in.programs_client import ProgramsClient


class Client(AskingClient, HistoryClient, BackClient, Protocol):
    @property
    def cards(self) -> CardsClient: ...

    @property
    def programs(self) -> ProgramsClient: ...

    @property
    def accounts(self) -> AccountsClient: ...

    def subscribe_changes(self, *subscribers: Callable[[Change], None]) -> None: ...

    def subscribe_asking(
        self, *subscribers: Callable[[AskingChange], None]
    ) -> None: ...
