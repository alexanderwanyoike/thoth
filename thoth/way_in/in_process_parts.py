from dataclasses import dataclass

from thoth.conversations import AskingChange, AskingJobs, Change, HistoryJobs
from thoth.programs import GoBack
from thoth.way_in.accounts_client import AccountsClient
from thoth.way_in.cards_client import CardsClient
from thoth.way_in.programs_client import ProgramsClient
from thoth.way_in.report_source import ReportSource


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
