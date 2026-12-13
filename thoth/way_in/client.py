from collections.abc import Callable
from typing import Protocol

from thoth.conversations import AskingChange, Change
from thoth.way_in.accounts_client import AccountsClient
from thoth.way_in.asking_client import AskingClient
from thoth.way_in.attachments_client import AttachmentsClient
from thoth.way_in.auto_mode_client import AutoModeClient
from thoth.way_in.back_client import BackClient
from thoth.way_in.cards_client import CardsClient
from thoth.way_in.connectors_client import ConnectorsClient
from thoth.way_in.embeds_client import EmbedsClient
from thoth.way_in.engine_client import EngineClient
from thoth.way_in.history_client import HistoryClient
from thoth.way_in.programs_client import ProgramsClient
from thoth.way_in.rules_client import RulesClient
from thoth.way_in.screen_client import ScreenClient
from thoth.way_in.skills_client import SkillsClient
from thoth.way_in.workspace_client import WorkspaceClient


class Client(AskingClient, HistoryClient, BackClient, Protocol):
    @property
    def screen(self) -> ScreenClient: ...

    @property
    def cards(self) -> CardsClient: ...

    @property
    def programs(self) -> ProgramsClient: ...

    @property
    def accounts(self) -> AccountsClient: ...

    @property
    def workspace(self) -> WorkspaceClient: ...

    @property
    def engine(self) -> EngineClient: ...

    @property
    def skills(self) -> SkillsClient: ...

    @property
    def connectors(self) -> ConnectorsClient: ...

    @property
    def rules(self) -> RulesClient: ...

    @property
    def auto_mode(self) -> AutoModeClient: ...

    @property
    def attachments(self) -> AttachmentsClient: ...

    @property
    def embeds(self) -> EmbedsClient: ...

    def subscribe_changes(self, *subscribers: Callable[[Change], None]) -> None: ...

    def subscribe_asking(
        self, *subscribers: Callable[[AskingChange], None]
    ) -> None: ...
