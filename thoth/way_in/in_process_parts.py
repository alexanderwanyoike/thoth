from dataclasses import dataclass

from thoth.conversations import AskingChange, AskingJobs, Change, HistoryJobs
from thoth.programs import GoBack
from thoth.way_in.accounts_client import AccountsClient
from thoth.way_in.attachments_client import AttachmentsClient
from thoth.way_in.auto_mode_client import AutoModeClient
from thoth.way_in.cards_client import CardsClient
from thoth.way_in.connectors_client import ConnectorsClient
from thoth.way_in.embeds_client import EmbedsClient
from thoth.way_in.engine_client import EngineClient
from thoth.way_in.programs_client import ProgramsClient
from thoth.way_in.report_source import ReportSource
from thoth.way_in.rules_client import RulesClient
from thoth.way_in.screen_client import ScreenClient
from thoth.way_in.skills_client import SkillsClient
from thoth.way_in.workspace_client import WorkspaceClient


@dataclass(frozen=True)
class InProcessParts:
    asking: AskingJobs
    history: HistoryJobs
    back: GoBack
    changes: ReportSource[Change]
    asking_reports: ReportSource[AskingChange]
    cards: CardsClient
    programs: ProgramsClient
    accounts: AccountsClient
    skills: SkillsClient
    connectors: ConnectorsClient
    rules: RulesClient
    auto_mode: AutoModeClient
    workspace: WorkspaceClient
    engine: EngineClient
    screen: ScreenClient
    attachments: AttachmentsClient
    embeds: EmbedsClient
