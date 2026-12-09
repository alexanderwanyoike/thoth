from dataclasses import dataclass, field

from thoth.conversations import AskingChange, Change
from thoth.glib_loop import MainLoopReports
from thoth.programs import ProgramChange
from thoth.way_in import EngineState


@dataclass(frozen=True)
class RuntimeReports:
    changes: MainLoopReports[Change] = field(default_factory=MainLoopReports)
    asking: MainLoopReports[AskingChange] = field(default_factory=MainLoopReports)
    engine: MainLoopReports[EngineState] = field(default_factory=MainLoopReports)
    programs: MainLoopReports[ProgramChange] = field(default_factory=MainLoopReports)
