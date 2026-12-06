from thoth.accounts import Method, ModelInfo, Provider, SignIn, SignInPage, SignInState
from thoth.connectors import Connector, State
from thoth.context import ContextUse
from thoth.conversations import HistoryRead, PanelRead, WorkspaceLocation
from thoth.engine import FileChange, ModelRef, Past, PastTurn
from thoth.permissions import Answer
from thoth.picker import Entry, Reference
from thoth.programs import (
    BackOutcome,
    ChangesRead,
    Installed,
    PreparedProgram,
    Program,
    ProgramChange,
    ProgramState,
    WentBack,
)
from thoth.proposals import Proposal
from thoth.saved_rules import SavedRule
from thoth.settings import Models
from thoth.skill_rules import SkillInfo
from thoth.status import Status
from thoth.way_in.engine_state import EngineState

RECORDS: dict[str, type[object]] = {
    "account_method": Method,
    "model_info": ModelInfo,
    "provider": Provider,
    "sign_in": SignIn,
    "sign_in_page": SignInPage,
    "sign_in_state": SignInState,
    "connector": Connector,
    "connector_state": State,
    "context_use": ContextUse,
    "history_read": HistoryRead,
    "panel_read": PanelRead,
    "workspace_location": WorkspaceLocation,
    "file_change": FileChange,
    "model_ref": ModelRef,
    "past": Past,
    "past_turn": PastTurn,
    "entry": Entry,
    "reference": Reference,
    "changes_read": ChangesRead,
    "prepared_program": PreparedProgram,
    "program": Program,
    "program_change": ProgramChange,
    "program_state": ProgramState,
    "went_back": WentBack,
    "proposal": Proposal,
    "saved_rule": SavedRule,
    "models": Models,
    "skill_info": SkillInfo,
    "engine_state": EngineState,
}

ENUMS: dict[str, type[object]] = {
    "answer": Answer,
    "back_outcome": BackOutcome,
    "installed": Installed,
    "status": Status,
}
RECORD_TAG = {kind: tag for tag, kind in RECORDS.items()}
ENUM_TAG = {kind: tag for tag, kind in ENUMS.items()}
